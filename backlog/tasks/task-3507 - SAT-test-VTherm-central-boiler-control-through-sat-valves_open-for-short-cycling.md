---
id: TASK-3507
title: >-
  SAT: test VTherm central-boiler control through sat/valves_open for short
  cycling
status: To Do
assignee: []
created_date: '2026-12-17T16:11:00Z'
updated_date: '2026-12-17T16:15:00Z'
labels:
  - sat
  - integration
  - needs-maintainer-ok
dependencies: []
priority: low
ordinal: 1412000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
VTherm 13.0.0-alpha1 (c269d8a) switches a central boiler with an HA service call when the active-device count or the summed device_power*on_percent reaches a threshold (feature_central_boiler_manager.py:241); its versus page proposes 'SAT on the boiler, VTherm in each room' and says the combination is untested. The natural coupling to our firmware is that service publishing set/<node>/sat/valves_open 1/0 (MQTTstuff.ino:690-695). With valves_open false, SAT sends CS=10, MM and CH=0 every tick and returns before the PWM and minimum-burn logic (SATcontrol.ino:8948-8962); so VTherm toggling every 5-minute TPI cycle may bypass the 180 s minimum burn and the starts-per-hour limit. This task measures that, and if it is real, puts the behaviour question to Sergeant D. Background: docs/sat/vtherm-comparison-2026-11-13.md (TASK-1879) lesson C already warned against TPI on/off of a modulating boiler.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Replay or bench run on the current dev build: VTherm-like valves_open toggling (5 min TPI cycle, over_switch and over_valve patterns) with burner starts, burn times and CS/CH per tick recorded in the build ledger
- [ ] #2 Result states whether valves_open=false can end a burn shorter than 180 s or exceed the starts-per-hour limit, with the capture as evidence
- [ ] #3 If it can: one question to Sergeant D (options: A keep as is and document VTherm activation delay as the mitigation, B make valves_open=false respect minimum burn, C rate-limit valves_open transitions), recorded in open-questions.md, answered or SD-AUTO decided, before any code change
- [ ] #4 A user-facing note in the docs on coupling VTherm to SAT (topics, activation delay, over_valve preferred), matching the outcome
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17: add option D to the AC3 question: an activation delay on valves_open false->true before SAT starts the burner (VTherm waits for valves to open, feature_central_boiler_manager.py:266-269), so the boiler does not start into a closed circuit.
<!-- SECTION:NOTES:END -->
