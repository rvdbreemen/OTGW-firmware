---
id: TASK-3507
title: >-
  SAT: test VTherm central-boiler control through sat/valves_open for short
  cycling
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-17T16:11:00Z'
updated_date: '2026-12-25T13:29:11Z'
field_updated_at:
  content: '2026-12-25T13:29:11.960Z'
labels:
  - sat
  - integration
  - needs-maintainer-ok
dependencies: []
modified_files:
  - tests/test_sat_valves_open_cycling_3507.py
priority: low
ordinal: 1412000
workflow_history:
  - at: '2026-12-25T13:29:11Z'
    checked: {ac: [1, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
VTherm 13.0.0-alpha1 (c269d8a) switches a central boiler with an HA service call when the active-device count or the summed device_power*on_percent reaches a threshold (feature_central_boiler_manager.py:241); its versus page proposes 'SAT on the boiler, VTherm in each room' and says the combination is untested. The natural coupling to our firmware is that service publishing set/<node>/sat/valves_open 1/0 (MQTTstuff.ino:690-695). With valves_open false, SAT sends CS=10, MM and CH=0 every tick and returns before the PWM and minimum-burn logic (SATcontrol.ino:8948-8962); so VTherm toggling every 5-minute TPI cycle may bypass the 180 s minimum burn and the starts-per-hour limit. This task measures that, and if it is real, puts the behaviour question to Sergeant D. Background: docs/sat/vtherm-comparison-2026-11-13.md (TASK-1879) lesson C already warned against TPI on/off of a modulating boiler.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Replay or bench run on the current dev build: VTherm-like valves_open toggling (5 min TPI cycle, over_switch and over_valve patterns) with burner starts, burn times and CS/CH per tick recorded in the build ledger
- [x] #2 Result states whether valves_open=false can end a burn shorter than 180 s or exceed the starts-per-hour limit, with the capture as evidence
- [x] #3 If it can: one question to Sergeant D (options: A keep as is and document VTherm activation delay as the mitigation, B make valves_open=false respect minimum burn, C rate-limit valves_open transitions), recorded in open-questions.md, answered or SD-AUTO decided, before any code change
- [x] #4 A user-facing note in the docs on coupling VTherm to SAT (topics, activation delay, over_valve preferred), matching the outcome
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17: add option D to the AC3 question: an activation delay on valves_open false->true before SAT starts the burner (VTherm waits for valves to open, feature_central_boiler_manager.py:266-269), so the boiler does not start into a closed circuit.

2026-12-17 measurement (host, real SAT loop + PIC queue + boiler-frame hooks of tests/test_sat_loop_integration.py, model boiler 24 kW / 20 % min mod / 60 s min off; new test tests/test_sat_valves_open_cycling_3507.py, run on dev 5559829 source with g++). 60 min after a 20 min warm-up (outside 8 C, room 19 C, target 20 C):

baseline (valves_open always 1): 1 start, burn 719 s, 0 burns < 180 s. duty50 (150 s open / 150 s closed, 5 min cycle): 2 starts, both 120 s, both ended within one tick of valves_open=0. duty20 (60 s / 240 s): 11 starts in the hour, all 60 s, all ended by valves_open=0.

Conclusion: yes. valves_open=0 ends a burn at once (CS=10 puts the flame out before CH=0 reaches the wire), below SAT's own 180 s minimum burn, and starts caused by valves_open are not counted against the 3-4 per hour PWM start limit (duty20: 11/h). Limits: model boiler (a real boiler's own anti-cycling can hold it off longer); host simulation of the source, not a dev build on the bench, and no build-ledger line (OTGW-field-data not in this session), so AC1 stays open for the bench-tester.

VTherm check (c269d8a): for over_switch the boiler's active-device count follows the switch's observed state (underlyings.py:492-496), so the central boiler toggles with every TPI on/off phase; for over_valve a device is active while the opening exceeds the threshold (underlyings.py:1531-1536), so no per-cycle toggling. The activation delay applies to switching on only (feature_central_boiler_manager.py:266-272); switching off is immediate (:274-291).

Draft question for Sergeant D (to be queued in docs/sat/decisions/open-questions.md by the coordinator; the decisions submodule is not available in this session): 'When an outside system (for example a room controller like Versatile Thermostat) closes all valves through sat/valves_open while the burner is lit, SAT now stops the burner at once. In a simulation an on/off room controller with a 5-minute cycle gave burns of 60 s and 11 starts per hour, past our 180 s minimum burn and our 3-4 starts per hour. Options: A) keep it, document it, and advise valve-based room control and a long activation delay; B) valves_open=0 waits for the 180 s minimum burn like the tolerance band does; C) count valves_open starts against the PWM start limit and hold CH off until a start is allowed; D) B plus a delay before a valves_open 0->1 start. Recommendation: D, because it keeps both protections that already exist for SAT's own decisions and costs at most 180 s of heat into closed valves (the bypass valve of the boiler must carry it).'

Part of the feature-parity epic TASK-3514 (2026-12-17): this task closes a VTherm 13.0 / SAT 5.1.0 parity gap and counts toward re-scoring the comparison tables.

2026-12-20 architect: Q-VALVES1 was decided under the 24 hour rule as SD-AUTO-20261220-01, option A. It is our own advice, not Sergeant D's decision; his later answer beats it. The question was posted in #dev-sat-mqtt (message 1583843401281835081, 2026-12-19 14:48 local); no answer from him by 2026-12-20 14:48 local; he was told in message 1584206207239987291 (14:49 local). The register entry number follows when it is pushed.

Decision: when sat/valves_open goes to 0 SAT keeps stopping the burner at once (CS 10, MM max, CH 0, PWM paused; SATcontrol.ino:9049-9063 at 94e9b3d38). No code change and no wait in the valves path. We document it (manual chapter 5, EN and NL, commit 622eba85d) and advise valve-based room control and a long activation delay in the room controller, for example Versatile Thermostat.

Options B, C and D (a wait like the cold cutoff wait, ADR-350) were not chosen. If he answers one of them, the work starts with an ADR amending ADR-350 (it leaves the valves path untouched) before any code. The simulation facts stay labelled: gas boiler model only, no real installation, no heat pump measurement.

2026-12-22 architect: host test on origin/dev c6d25b5d6 (src equal to b190fb2, beta.706): 3 tests OK. 60 minutes per pattern: valves_open always on 1 start, no burn under 180 s; 150 s on and 150 s off 2 starts, both under 180 s; 60 s on and 240 s off 11 starts, all under 180 s and all ended by valves_open. Ledger line added to 2.0.0-beta.706+b190fb2; log OTGW-field-data/_tests_3507/2026-12-22_c6d25b5d6_host.log. AC1 stays open: the run records no CS and CH per tick and has no over_valve pattern.

2026-12-22 architect, developer job for AC1, step 1 of 2, the over_valve pattern. Extend tests/test_sat_valves_open_cycling_3507.py. Source fact (VTherm c269d8a, noted above): with over_valve a device stays active while its opening is above the threshold (underlyings.py:1531-1536), so valves_open does not follow the 5 minute cycle. Pattern overvalve, 60 minutes after the same 20 minute warm-up: valves_open 1 for 40 minutes (8 whole cycles), 0 for 10 minutes (2 cycles, all rooms warm), then 1 for 10 minutes. The changes fall on a 5 minute cycle border. The 40, 10 and 10 minutes are our choice, not a VTherm value; say so in the test. Keep baseline, duty50 and duty20 (the over_switch cases) as they are.

Step 2 of 2, the output. For every pattern one CSV with one row per SAT control tick (30 s) and these columns: pattern, t_s (seconds since the start of the pattern), valves_open (0 or 1), cs_c (the last CS value SAT sent, C), ch (the last CH value sent, 0 or 1), mm_pct (the last MM value sent), flame (0 or 1, the model boiler), flow_c (the model flow temperature), room_c. Next to it the existing summary table (starts, shortest and median burn, burns under 180 s, burns ended by valves_open) with a row for overvalve. The new assertion for overvalve: the closing gives CS 10 and CH 0 within one control tick; do not assert a number of starts, only record it. Store the CSV files in OTGW-field-data/_tests_3507 and add one ledger line for the build tested, with the path. No firmware change.

2026-12-22 architect, AC3: no new question. Q-VALVES1 already asked exactly this on 2026-12-19 and was decided under the 24 hour rule as SD-AUTO-20261220-01, option A: our own advice, open to Sergeant D's correction. It is register entry 693, written locally and not pushed yet; AC3 is ticked when the register push has landed. Today's test gives the same numbers as the simulation the question was based on, so it is no new fact. AC4: the manual text is on dev (docs/manuals/en/ch05-sat-thermostat.md:65 and docs/manuals/nl/h05-sat-thermostaat.md:70), read today; it names the topic, the missing minimum burn, valve-based control and the switch-on delay, and matches the outcome.

2026-12-25 otgw-docs, evidence opened and read back. #1: build ledger 2.0.0-beta.706, line of 2026-12-22 04:30: the real SAT loop of e3f8d8a22 (on dev; the current code at that moment) with a model boiler, 60 minutes per pattern. Two on/off patterns of a 5 minute cycle (150 s on and 60 s on) and two over_valve patterns, with starts and burn times in the line and CS and CH per control tick in the CSV files of OTGW-field-data/_tests_3507/2026-12-22_ac1/. Limits: not a real boiler, SAT has changed since, and the test that wrote the CSV files (7a6d2973d) is not on dev.
#3: Q-VALVES1 is in open-questions.md as decided under the 24 hour rule, and register entry 693 records it (SD-AUTO-20261220-01, option A, open to correction). Both are in the register version that dev points to.
<!-- SECTION:NOTES:END -->
