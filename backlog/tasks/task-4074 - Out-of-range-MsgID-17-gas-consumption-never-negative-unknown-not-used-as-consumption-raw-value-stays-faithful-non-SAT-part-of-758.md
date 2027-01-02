---
id: TASK-4074
title: >-
  Out-of-range MsgID 17: gas consumption never negative, unknown not used as
  consumption, raw value stays faithful (non-SAT part of #758)
status: To Do
assignee:
  - '@claude-dev'
created_date: '2027-01-02T17:35:43Z'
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
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Split from TASK-4045 on coordinator order (2027-01-02 17:33) after smoth90's capture (GitHub #758 comment 8312326833): the non-SAT parts of out-of-range MsgID 17 (relative modulation) that are wrong now and can be fixed without Sergeant D. Evidence: Immergas reports ID 17 outside 0-100 tied to boiler parameter 12 (-100 at 0, 126 at 80), not real modulation (see TASK-4045 notes; capture OTGW-field-data/_evidence/gh758_2027-01-02_smoth90_otgw-log-2027-01-02T17-10-19.txt). Current 2.x: sat/consumption and sat/consumption_dhw use RelModLevel/100 directly (SATcontrol.ino:6861-6862), so -100 gives negative gas use and 126 gives 126% of max; the raw display paths show -100.00/126.00 faithfully. SAT control, self-tune, power/energy, capacity and boiler status uses stay untouched here: they wait for Sergeant D's answer to Q-IM17 under TASK-4045. Optional 0% display is a UI choice for Robert, not in this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Gas consumption topics sat/consumption and sat/consumption_dhw (SATcontrol.ino:6861-6862) never become negative and never exceed the max consumption setting from an out-of-range RelModLevel: a value outside 0..100 (or NaN) is treated as unknown and not used in the formula (no value computed from it: with no valid modulation 0, otherwise keep the last valid value); host test red on the old code (with -100 the old formula goes negative and 126 goes above max), green after
- [ ] #2 The raw MsgID 17 value stays faithful everywhere it is displayed or published (OT MQTT topic, HA sensor, REST/otmonitor, web UI, OLED, webhook, graph): -100.00 and 126.00 as received, no clamping there; check graphHistory/OLED/webhook for range assumptions and fix only display corruption without clamping the raw value; docs note that values outside 0..100 mean unknown (SAT meaning per TASK-4045)
- [ ] #3 No SAT control, self-tune, power/energy, capacity or boiler status behaviour changes here: those uses of RelModLevel (SATcontrol.ino:7104-7107 power clamp, 3790-3794 satGetActualModulation cast, 10221 self-tune input, 7404 reliability, 1165 boiler status, 9177 boiler-does-little, 7957 self-tune min-mod) stay as they are until Sergeant D answers Q-IM17 under TASK-4045
- [ ] #4 Tests: host tests for the consumption formula and the raw display path red on the old code and green after; evaluate --quick gives no new FAIL; MQTT docs updated where sat/consumption is described
- [ ] #5 Evidence: host test run and result quoted; no bench needed unless a display path changes on hardware; done only with evidence per criterion
<!-- AC:END -->
