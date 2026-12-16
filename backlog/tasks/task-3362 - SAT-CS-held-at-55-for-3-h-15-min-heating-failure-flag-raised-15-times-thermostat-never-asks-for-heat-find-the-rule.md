---
id: TASK-3362
title: >-
  SAT: CS held at 55 for 3 h 15 min, heating-failure flag raised 15 times,
  thermostat never asks for heat (find the rule)
status: Done
assignee:
  - sat-evidence
created_date: '2026-12-10T07:54:07Z'
updated_date: '2026-12-16T19:58:05Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1310000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Field finding of the daily telemetry pull of 10 Dec 2026 (build 2.0.0-beta.574+46af8c8; evidence is local: OTGW-field-data/remote-telemetry/daily_2026-12-10/<4-character unit name in INDEX.md>/report.md, never copied into the repo). A unit whose thermostat never asks for heat (CH enable clear in 49007 of 49007 MsgID 0 thermostat frames, thermostat setpoint 18.0 for the whole day) has follow thermostat ON, push setpoint OFF and curve self-tune OFF. SAT drives central heating there from MQTT sat/climate_target messages (64 that day, preset values 21.0 and 18.0 matched by value). Timeline of 9 Dec, local time: 13:39:56 climate_target 23.0; 13:40:26 SAT resumes heating (target minus room 2.19, CH off 8400 s); 13:40:56 the PID asked 182.5 C, SAT limited it to the maximum 55.0 and went to continuous (SATcontrol.ino:8775, :8828 at 46af8c8); flame lit 13:41:46; the heating-failure check (SAT_HF_WINDOW_MS 900000 and SAT_HF_MIN_RISE_C 0.5, SATcontrol.ino:8267-8268, :8344 at 46af8c8) flagged the room rise of every 15 minute window at CS 55: 13:55:56, 14:10:56, then after a software reset at 14:23:55 from 14:39:55 to 17:39:56, 15 windows with rises between -0.10 and +0.24 C; SAT room value 20.81 C at 13:55 and 21.65 C at 17:39 (+0.84 C in 3 h 44 min) against a target of 23.0; flow 55 to 57 C; outside 1.2 to 10.0 C that day; one flame run of 11686 s (14:25:42 to 17:40:28 after the reset). At 17:40:03 a climate_target of 21.0 ended it (heating paused 17:40:26, rooms 0.63 above target). The ticks carry p=16.11 at an error of +0.3 C and p=-93.44 at -2.4 C, so every resume from an off phase requests far above 55 (149.0, 182.5, 214.5 at errors of 2.00 to 2.30 C) and is clamped to 55. Question of this task: which rule and which timers kept CS at 55 for the whole 3 h 15 min, and does the heating-failure flag change anything in control, while the room rose 0.2 C an hour. Related: TASK-3340 (follow thermostat ON but the SAT target does not follow the thermostat setpoint; this is a second unit in that area, here the thermostat never asks for heat and the target comes from MQTT). No fix design in this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Reproduce from the field data first: replay or a host test through the real SAT chain with the local 9 Dec ticks (13:40:26 to 17:40:26: target 23.0, SAT room 20.81 to 21.65 C, max setpoint 55, outside about 7 C) shows CS held at 55 and the heating-failure flag raised in 15 windows; name the data used (local path, never copied into the repo) and state how closely the replay matches the logged SATEVENT lines
- [x] #2 Name the rule and the timers that kept CS at 55 for the whole run (PID output against the maximum clamp, any hold or minimum-time timer, PWM or mode rules), with file:line at 46af8c8 and at current origin/dev, each opened in the session that writes the note
- [x] #3 State whether the heating-failure flag (state.sat.bHeatingFailure) changes anything in this run: list every reader of the flag with file:line and say for each whether it altered CS, the mode or the self-tune exclusion; say plainly when none did
- [x] #4 Say what is not found: why the room rose only 0.2 C an hour at full output is not in the telemetry; list what would show it (a second sensor, valve state) without guessing a cause
- [x] #5 No fix design in this task: the Final Summary names the cause with file:line and the evidence per AC, and lists follow-up tasks for the coordinator to create; check the finding against the Sergeant D register at HEAD before any SAT behaviour is called a defect
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
lane sat-evidence started 2026-12-11, worktree wt-sat-evidence

2026-12-11 lane sat-evidence (landed on origin/dev: 49d019f4e, tests/ only, no src). Evidence as reported by the coordinator; the notes file sat_evidence_lane_notes_2026-12-11.md was NOT opened by otgw-docs (not found on disk by otgw-docs). Re-run by otgw-docs on 0eac99cc5 in wt-sat-evidence: tests/test_sat_hf_clamp_replay_3362.py PASS, 14 tests, 2 skipped (155 s). Reported: post-rebase runs 14 OK, replay 15 of 15 windows, 4 mutants red. AC1: the replay reproduces CS held at 55 with the heating-failure flag in 15 of 15 windows; the duty field was not compared. AC2 and AC3: named in the lane notes with file:line. AC5: no fix design in this task. AC4 stays open: why the room rose only 0.2 C per hour at full output is not in the data.

2026-12-11 otgw-docs, correction of the previous note: the lane notes file WAS found and opened: OTGW-field-data/_comms/sat_evidence_lane_notes_2026-12-11.md (field-data repo, 4950 B, local, not for this repo). It holds: the post-rebase runs (evaluate.py --quick 111 total, 104 passed, 0 failed; rule 15 test 8 OK; replay test 14 OK with OTGW_3362_TICKS and OTGW_3362_EVENTS set, 470 field ticks with CH and flame in continuous, none off 55.0, 15 replay windows = 15 logged windows, identical), the AC2 chain table at 46af8c8 versus HEAD with file:line (SATcontrol.ino lines +47 at HEAD, SATcycles.ino and SATpid.ino unchanged), the rule 7 reading of 5.1.0 pwm.py:201-217 and :330 with the refutation attempt, and the 7 Dec audit citations. The 2 skips in my earlier run of tests/test_sat_hf_clamp_replay_3362.py (14 tests, 2 skipped) are the two FieldReplay cases, skipped with the message 'SKIPPED LOUDLY: set OTGW_3362_TICKS and OTGW_3362_EVENTS to the local field files'; they run only with the local field files, which the lane did, so AC1 and AC3 rest on the lane run with the env vars (14 OK), not on a run anyone can repeat from the repo alone.

2026-12-16 otgw-architect, AC4 (from the task notes and the lane notes file sat_evidence_lane_notes_2026-12-11.md, local, read now; no data re-checked, nothing run). What the field data show: SAT room value 20.81 C at 13:55 and 21.65 C at 17:39 on 9 Dec (+0.84 C in 3 h 44 min), flow 55 to 57 C, outside 1.2 to 10.0 C, one flame run of 11686 s, CS clamped at 55 in 470 of 470 control ticks with CH and flame on. What is NOT found: why the room rose only about 0.2 C an hour at that output. The telemetry has one room value (the SAT room source) and boiler-side values. It has no second room sensor, no valve or TRV state, no per-radiator or return-line temperature, and no information on how much heat the house lost in that window (open windows, other heat sources). I name no cause.

AC4, what would show it: (a) a second independent room temperature in another room or at the radiator; (b) valve or TRV position per radiator, to see whether flow reached the room; (c) the return temperature next to the flow temperature, to see how much heat left the boiler circuit; (d) a note from the household for 9 Dec afternoon (windows, doors, other heating). Not checked by me: whether relative modulation and boiler capacity were in the daily report.md for that unit; that file is local in the field-data repo and was not opened in this session, so it is not claimed either way.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-16 by otgw-architect on the coordinator's order. Nothing run in this session; all from the task notes, the lane notes file and the repo.

Cause (AC2), same chain at 46af8c8 and at the HEAD of the lane (SATcontrol.ino lines +47 there; SATcycles.ino and SATpid.ino unchanged): the PID asked far above the maximum (182.5 C), atMax = pidOutput > maxSetpoint (SATcontrol.ino:8772 at 46af8c8, :8819 at HEAD), the request is clamped to the maximum (:8779, :8826), the final clamp (:8885, :8932), continuous mode via satApplyContinuous (:2501, :2537). PWM mode is left only from PWM mode (SATcycles.ino:1419) and the overshoot switch needs flow >= request + fPwmSwitchMargin (SATcycles.ino:1386), which a flow of 55 to 57 against a request clamped at 55 does not meet. So CS stayed at 55 because the clamp held it there and nothing in the chain released it; this is the designed behaviour of that chain, not a defect found.

AC3: the heating-failure flag (SAT_HF_WINDOW_MS 900000, SAT_HF_MIN_RISE_C 0.5, SATcontrol.ino:8267-8268 at 46af8c8) was raised in 15 of 15 windows. Readers: the REST and MQTT output (:4974, :5186), the diag event (:8989), the self-tune, which returns when not running (:7558). None altered CS, the mode or the self-tune exclusion in this run.

AC1: replay of the local 9 Dec ticks (470 ticks, none off 55.0) gives 15 replay windows = 15 logged windows, identical; tests/test_sat_hf_clamp_replay_3362.py 14 OK with OTGW_3362_TICKS and OTGW_3362_EVENTS set (lane run, evaluate.py --quick 111 total, 104 passed, 0 failed), landed as 49d019f4e (tests only). Limit: without the local field files the two FieldReplay cases skip, so AC1 and AC3 rest on the lane run, not on a run anyone can repeat from the repo alone. The duty field was not compared.

AC4: see the note of 2026-12-16: the cause of the slow room rise is not in the data; what would show it is listed. AC5: no fix design here. I did not re-open the Sergeant D register in this session; the lane ticked AC5 and I rely on that tick, nothing more. Follow-up tasks: the notes name none, so I list none and invent none. Related, already filed: TASK-3340. Candidate for the coordinator to decide: a task to add a second room sensor or valve state to the telemetry only if Robert wants this class of finding explained in future.
<!-- SECTION:FINAL_SUMMARY:END -->
