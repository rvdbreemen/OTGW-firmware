---
id: TASK-3575
title: >-
  SAT self-tune: settle gate after a target change (VTherm 13.0 lesson), measure
  first, then a Sergeant D question
status: Done
assignee:
  - '@otgw-heap'
created_date: '2026-12-18T13:23:00Z'
updated_date: '2026-12-27T04:27:06Z'
field_updated_at:
  assignee: '2026-12-26T07:31:43.126Z'
  content: '2026-12-27T04:27:06.446Z'
  status: '2026-12-27T04:27:06.446Z'
labels:
  - sat
  - self-tune
  - research
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1468000
workflow_history:
  - at: '2026-12-25T13:29:13Z'
    checked: {ac: [3]}
  - at: '2026-12-27T04:27:06Z'
    from: In Progress
    status: Done
    checked: {ac: [4]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
VTherm 13.0.0-alpha1 auto-TPI does not learn until about 3 x the cycle time has passed after a setpoint change and the room is within 0.3 C of the target (read once in auto_tpi_manager.py at commit c269d8a by one reader on 2026-12-17; line numbers not verified, open them again before citing). Our curve self-tune has no such gate: the exclusion reasons (SATcurveTune.h:91-95) cover DHW, sun, PWM, flame off, min modulation, coefficient change, few ticks, no room, diagnostics events and SAT off, but not a target change. Hours right after a setpoint step (a schedule, a preset, a night setback) feed the day-part balanced offset E of the ADR-320 clock path. Sergeant D's warm-up/floating phase split (entry 306, ADR-228/230) may already be meant to absorb that transient, so a gate can conflict with his design. Data first: no behaviour change before his answer or the 24 h rule. Robert, 2026-12-17: 'Maak taken voor de settle gate en OLS-identificatie'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host simulation on the TASK-3517 clock-path harness (tests/test_sat_tuner_convergence_clock_3517.py) with a daily setpoint schedule (e.g. 21 C day / 17 C night, and a preset step): steps, sign flips and final error with and without a test-only settle gate (exclude counted hours until N hours after a target change of >= 0.5 C and |error| <= 0.3 C), over at least 5 seeds; numbers and noise floor in the notes
- [x] #2 Field check: in at least one tester capture with a setpoint schedule, the share of counted tuner hours that fall within N hours after a target change, and their E against the other hours
- [x] #3 Question drafted for Sergeant D naming entries 306 and the ADR-228/230/320 entries and whether each agrees; options (A no gate, the phase split covers it; B gate as above; C gate only on downward steps), each with consequence, file:line and the simulation numbers; handed to the coordinator for the register check and open-questions.md
- [x] #4 Answer (or SD-AUTO after 24 h) recorded in the register before any implementation; if B or C: new exclusion reason with its per-reason counter, host test, docs/api update, bench soak line
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Renumbered from TASK-3572 on 2026-12-18: dev gave TASK-3572 to another task in the same hour (the id collision of parallel lanes); PR rvdbreemen/OTGW-firmware#724 still names TASK-3572.

AC1 run 2026-12-18, tests/test_sat_tuner_settle_gate_3575.py (TASK-3517 clock-path harness with the real SATcontrol.ino tuner code; test-only edits: a target schedule, a settle gate that calls satCurveTuneNoteNotControlling() for every tick until >= gateH hours after a target change AND |target - tin| <= 0.3 C, flameOn false at the flow floor, optional integral reset on a target change). Means over 5 seeds, c_true 1.8, start 1.0, 120 days. Columns: steps | sign flips | final coefficient | max |final-1.8| over seeds | tail-30-day sd | days to within 0.2 | share of hours gated.
noise 0.0: const none 4.0|0|1.77|0.03|0.000|1|0 ; 20/17 none 186.2|132.8|1.84|0.20|0.084|2|0 ; 20/17 gate2 4.0|0|1.77|0.03|0.000|2|0.31 ; 20/17 gate4 4.0|0|1.77|0.03|0.000|2|0.34 ; 20/17 gate2 down-only 6.0|1.0|1.80|0.00|0.000|1|0.14 ; 20/18.5 none 4.0|0|1.80|0.00|0.000|1|0 ; 20/18.5 gate2 3.2|0|1.64|0.20|0.000|2|0.25 ; 20/17 none resetI 235.0|230.0|2.00|0.20|0.000|2|0 ; 20/17 gate2 resetI 4.0|0|1.76|0.04|0.000|3|0.28
noise 0.2: const 4.4|0.4|1.80|0.01|0.010|1|0 ; 20/17 none 147.8|104.0|1.81|0.14|0.093|2|0 ; 20/17 gate2 4.4|0.4|1.77|0.04|0.012|3|0.31 ; 20/17 gate4 4.2|0.2|1.74|0.19|0.017|3|0.35 ; 20/17 gate2 down 47.4|35.8|1.90|0.25|0.089|1|0.14 ; 20/18.5 none 53.6|42.4|1.81|0.04|0.065|1|0 ; 20/18.5 gate2 4.8|0.8|1.78|0.04|0.010|2|0.25 ; 20/17 none resetI 222.6|211.2|1.94|0.20|0.070|2|0 ; 20/17 gate2 resetI 5.6|1.0|1.77|0.08|0.013|3|0.28
noise 0.4: const 28.8|19.4|1.83|0.09|0.082|1|0 ; 20/17 none 130.6|91.2|1.91|0.22|0.128|2|0 ; 20/17 gate2 26.0|17.6|1.74|0.13|0.094|2|0.32 ; 20/17 gate4 23.6|15.0|1.76|0.13|0.087|2|0.36 ; 20/17 gate2 down 67.4|44.8|1.93|0.23|0.105|1|0.14 ; 20/18.5 none 75.2|52.6|1.83|0.13|0.116|1|0 ; 20/18.5 gate2 23.8|15.2|1.82|0.06|0.083|2|0.27 ; 20/17 none resetI 184.2|152.2|1.96|0.34|0.124|2|0 ; 20/17 gate2 resetI 28.8|19.2|1.78|0.10|0.081|3|0.29

AC1 reading: noise floor = the constant-target rows (0.2 C: ~4 steps, sd 0.01; 0.4 C: ~29 steps, sd 0.08). A 3 K night setback without a gate makes the tuner hunt +-0.2 around the true value (1.6 <-> 1.8 <-> 2.0): 130-186 steps and 90-133 sign flips in 120 days at every noise level, tail sd 0.08-0.13, i.e. far above the floor. Cause (20-day trace): the morning recovery 17 -> 20 C drives the PI flow far above the curve, so the morning part pm reads +5 to +11 K while the night part pn is negative; E is biased and the reasons alternate parts_disagree / phases_agree. A 1.5 K setback only hunts once noise is present (54-75 steps). The gate (both directions, 2 h) brings every schedule back to the constant-target floor (4-5 steps at 0.2 C, 24-26 at 0.4 C) at a cost of 25-36 % of the hours; 4 h adds nothing over 2 h. A down-only gate is worse than no gate under noise (47-67 steps). Resetting the PI integral on a target change (what satResetControlState() does in the firmware, SATcontrol.ino:2293/3746) does not remove the hunting; it makes it worse (184-235 steps, final 1.94-2.00), and the gate still fixes it, so the result is not an artefact of the fixture PI keeping its integral.
AC1 deviations and limits: schedule 20/17 instead of 21/17 (same 3 K step) and the gate closes on every target change, not only on >= 0.5 C (all schedule steps here are >= 1.5 K, so the threshold does not change these runs). One plant model, the fixture PI instead of the firmware PID, flame state approximated by the flow floor, synthetic gaussian noise; no field data (AC2 open). The gate's 25-36 % hour cost lengthens time to within 0.2 by about one day. Test run: Ran 2 tests in 51.4 s, OK.

AC3 draft written 2026-12-18: docs/sat/research/2026-12-18-settle-gate-question-draft.md (entries 302-306, 585, 586/589, 591, 423 and ADR-228/230/320 checked against their ADR citations; the register itself was not reachable in this session, so the coordinator checks it). Options A no gate, B gate both directions 2 h and 0.3 C, C downward only; recommendation B. Handed to the coordinator session 'The boss' for the register check and open-questions.md. AC3 stays open until the coordinator confirms it is queued.

2026-12-22 architect, AC2 field check: remote telemetry of four units with a changing target (8 to 17 December, beta.574 to beta.635, all on the ADR-320 clock path). Clean case, a 1 C setback at fixed times: 17 of 60 counted hours (28 percent) lie within 2 h after a target change, median size of the hourly offset 8.1 C against 1.3 C for the other counted hours. The other three units: 43, 55 and 53 percent; two of them have far-off other hours too (14 and 16 C), so the 2 h split does not separate good from bad there. The offset is the logged hourly mean (SATTUNEH mean), because E exists only per window.

AC2, cost of option B on the same data (recomputed, with the 4 h limit): 27, 49, 72 and 50 percent of the counted hours drop out, against 25 to 36 percent in the simulation. In two units part of the hours that B keeps sit at the 10 C minimum setpoint (10 of 24 and 5 of 17, median offset 15 to 17 C); why the tuner counts them is not traced. Not shown by this data: whether the coefficient ends up better with B. Tables, limits and question version 6: docs/sat/research/2026-12-22-settle-gate-field-check-and-question-v6.md. Scripts and hourly tables: OTGW-field-data/remote-telemetry/_ac2-3575-2026-12-22.

Side finding, separate defect: the day-parts of the self-tune follow UTC, not the local clock that ADR-320 P3 asks for (localtime_r at SATcontrol.ino:8026-8037, configTime(0, 0) at networkStuff.ino:1413, no time zone set in src). In the logs 64 window lines rebuild only with UTC, none only with Central European Time.

2026-12-25 otgw-docs, evidence opened and read back. #3: the drafts are docs/sat/research/2026-12-18-settle-gate-question-draft.md (table with entries 306, 302 to 304, 423, 585, 586, 589 and 591 against ADR-228, ADR-230 and ADR-320, and whether each agrees) and 2026-12-22-settle-gate-field-check-and-question-v6.md (options A, B and C with consequence, file:line and simulation numbers). open-questions.md has it as Q-SETTLE1, queued. It has not been posted, so there is no answer yet (#4).

The answer is B, for 2.0.0, from Sergeant D and Robert, 2026-12-26, 07:24 to 08:10 local (register entry 707; it supersedes entry 706). After a target change of 0.5 C or more, hours do not count until 2 hours have passed and the room is within 0.3 C of the target, for at most 4 hours. Entry 340 is narrowed by this: the morning heat-up after a night setback no longer counts.

Robert, interactive in the coordinator session, 2026-12-26, 08:17, passed on by the coordinator: this goes into RC3. Built by otgw-heap, design by otgw-architect, version beta.957. #4 stays open until the gate is built and tested. Not in the answer and for the design: how an hour counts that is only partly inside the gate, and what a second target change within the 4 hours does. The limit of 4 hours is not simulated.

Built as option B of the register entry 707 and ADR-412, beta.992. After a change of the target of 0.5 C or more, an hour does not count until 2 hours have passed and the room is within 0.3 C of the target, at most 4 hours. New reason target_change with its own counter on REST and MQTT.

Static RAM: SatTune 472 to 476 B, measured with the ESP32-S3 compiler; the table of the MQTT counters keeps its size, because the reason "none" has no topic and lost its slot. Without this layout the task cost 24 B, more than the 16 B that were left under the limit. The size of the image follows from the build of the release candidate.

Closed-loop simulation: without the rule 219 to 227 steps and a coefficient of 1.90 to 2.00, with the rule 4 to 8 steps and 1.72 to 1.80; the true value is 1.8. The new tests are red on beta.944.

Criterion 4 stays open: the bench soak line of a build with this code is still missing.

2026-12-27, option B of register entry 707 is built (ADR-412, beta.1007). Reason target_change with its own counter: docs/api/README.md, MQTT.md and openapi.yaml. Host test tests/test_sat_tuner_settle_gate_3575.py: 3 of 3 green. On the code before the change the same test does not compile, because the settle code is not there; that is no red on behaviour. The difference in behaviour is in the simulation noted above (219 to 227 steps without the rule, 4 to 8 with it). Bench on the OTGW32 without PSRAM with beta.1014+f07e579, 1 run in a soak of 15 minutes, tuner hour shortened to 120 s: 3 hours before the target change counted, the 3 after it did not, with reason target_change, and the SAT page shows it. Not shown on a unit: that hours count again later, and real hours of 60 minutes.

On origin/dev in cb46d74c6 (RC4, beta.1017), 2026-12-27. The bench ran on beta.1014+f07e579; the firmware of beta.1017 differs from it only in version, date, build number and checksums (build ledger of beta.1017+322dde9).

Evidence: OTGW-field-data/_evidence/rc4-stack/redgreen (3575-new.log, 3575-old.log); ledger of beta.1014+f07e579, line of 01:38.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The self-tune of the heating curve does not learn while the room settles after a change of the target of 0.5 C or more: 2 hours and within 0.3 C, at most 4 hours (2.0.0-beta.1007, 4a81107b8; on dev in cb46d74c6). #1: simulation with and without the rule, 219 to 227 steps without it and 4 to 8 with it; the true coefficient is 1.8, the result 1.90 to 2.00 without and 1.72 to 1.80 with it. #2: telemetry of four units, 28 to 55 percent of the counted hours lie within 2 hours after a target change. #3: question Q-SETTLE1 with options A, B and C. #4: answer B in register entry 707, before this build; ADR-412 Accepted; reason target_change with its own counter in the docs; tests/test_sat_tuner_settle_gate_3575.py 3 of 3 green; bench soak of 15 minutes on an OTGW32 without PSRAM, beta.1014+f07e579. Limits: on the code before the change the host test does not compile, so that is no red on behaviour, the simulation shows the difference; on the unit the tuner hour was shortened to 120 s, and it was not shown that hours count again later; the limit of 4 hours is not simulated; no real house. Follow-up: none. Waivers: none.
<!-- SECTION:FINAL_SUMMARY:END -->
