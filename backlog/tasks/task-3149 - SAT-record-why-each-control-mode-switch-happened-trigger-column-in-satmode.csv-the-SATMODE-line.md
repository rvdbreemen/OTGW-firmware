---
id: TASK-3149
title: >-
  SAT: put the reason and its numbers for every control-mode switch in
  satmode.csv and the diagnostics, so a CSV-only capture explains it
status: To Do
assignee: []
created_date: '2026-11-28T04:23:00Z'
updated_date: '2026-12-23T06:45:37Z'
labels:
  - sat
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1192000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Re-scoped 2026-11-28 (coordinator, after BlueFlame found the narration in gruijter's telnet transcript). The reason for each switch EXISTS as a telnet narration line (satNarrate), but not in satmode.csv, not in the SATMODE debug line (satSetControlMode, SATcontrol.ino ~2034, prints only from= and to=) and not in the diag events (only no_ignition and heating_failure). A capture without the telnet narration cannot explain a switch. In the gruijter 30.84 h run (satmode.csv: time,from,to; 55 switches, 28 to PWM, 27 to continuous, counted first-hand): to continuous 17x PWM saturation (off_time=0 sustained), 8x heating off / PWM ended, 2x demand at the maximum setpoint; to PWM 17x flame-out fail-safe, 8x heating start, 3x sustained overshoot (BlueFlame's counts from the transcript, relayed). Goal: a reason code plus the numbers (flow, setpoint, margin, seconds) in satmode.csv and in the SATMODE line, taken from the same call that narrates. Narration sources (file:line at lane-poc-mm f1839f8dc): SATcycles.ino:1459 sustained overshoot to PWM, :1466 flame-out fail-safe to PWM, :1530 PWM saturation to continuous; SATcontrol.ino:2072 heating off / PWM ended, :4408 heating start, :4430 PWM restored after the restart, :8773 demand at the maximum setpoint, :4936 control_mode command, :8878 cold setpoint. No change in what the boiler is sent. Milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 satSetControlMode takes a reason and the SATMODE line prints it; every caller passes one of the triggers above
- [ ] #2 The capture tools (capture_summary / satmode.csv writer) show the reason column; a host test pins one reason per trigger on the real control loop
- [ ] #3 No change in what MM, CS, CH and mode the boiler is sent (existing SAT host tests green)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-28 otgw-poc-dev: first version said nothing carries the reason; the coordinator corrected it: the telnet narration does. Re-scoped to the CSV/diag column. Mode numbers: 1 = continuous, 2 = PWM (SATtypes.h:54, SAT_MODE_OFF=0, CONTINUOUS=1, PWM=2).

2026-11-28 otgw-poc-dev (first-hand from gruijter's transcript, beta.451/452): the thresholds the unit logged are: continuous to PWM switch 2.0 C / 60 s (3 lines: 'flow X stayed above setpoint Y + 2.0 for 60 s'; Sergeant D entry 407, ADR-254; code SATcycles.ino:34-35, SATtypes.h:566) and flame-out fail-safe 3.0 C / 30 s (17 lines; entry 429; SATcycles.ino:36-37). ADR-249 (1.5 C / 30 s, fail-safe 3.5) is the stale reading, partly superseded by ADR-254; no behaviour gap. The 3.5 to 3.0 change of entry 429 may not be in ADR-254: architect checks the ADR-254 text and the README pointer; no new ADR unless he says so.

2026-11-28 correction (otgw-architect, verified by otgw-poc-dev at lane-poc-mm f1839f8dc): the constants are SATcycles.ino:35 (SAT_OVERSHOOT_SUSTAIN_MS 60000) and SATcycles.ino:41-42 (SAT_OVERSHOOT_FAILSAFE_DELTA_C 3.0, SAT_OVERSHOOT_FAILSAFE_SUSTAIN_MS 30000), not :34-37 as in the note above; SATtypes.h:566 and settingStuff.ino:736 are right. ADR-254 was read in full by the architect: no gap, fail-safe 3.0 C is in it (:97, :113, :131, :163); the 3.5 C lines are history.

2026-12-23: code for this task exists on the local branch lane/sat-ctl (5a993f4d0, 2026-12-15; branch tip bfe877145). Not landed, not checked against today's dev. No status change.
<!-- SECTION:NOTES:END -->
