---
id: TASK-3311
title: >-
  SAT: the end-of-cycle OVERSHOOT verdict switches continuous to PWM during a
  heating-off (cold cutoff, summer, valves closed), which entries 410/417 forbid
  for the live rules (Q-VERDICT1)
status: To Do
assignee: []
created_date: '2026-12-07T06:50:44Z'
labels:
  - sat
  - needs-sergeant-d
milestone: 2.0.0
dependencies: []
ordinal: 1282000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by the TASK-2978 TLC model (rule BAND_7) and confirmed by a second reader. Our firmware at origin/dev fb61400a2: satCycleApplyEndOfCycle (SATcycles.ino:1037-1046) switches CONTINUOUS to PWM on an OVERSHOOT class with no heater-state gate. During a cold cutoff, summer mode or valves closed, fFinalSetpoint is 10 C (SATcontrol.ino:8887-8889, :8629, :8646), and the 1 Hz tail sample reads it (SATcycles.ino:983). Flame seconds after CH=0 therefore count as flow-10 and lift p90 above 3.0. The kind gate (SATcycles.ino:820, at least 80 percent CH samples) narrows it to about 18 s or more of flame after CH=0. Since TASK-3255 (entry 593) PWM stays paused through the heating-off (SATcontrol.ino:1829-1834), so heating comes back in PWM. Field: two cases (26 Nov and 29 Nov, one tester): Heating off, then Flame off cycle overshoot, then Control mode PWM (the last cycle overshot). Register: entries 410 and 417 gate only the live CONT to PWM rules; 593 says nothing on a mode change during the pause. Alex SAT 5.1.0 (9c2fad9) behaves the same: heating_control.py:339-353, pwm.py:298-302, heating_control.py:305, :327. Decision is Sergeant D's: question Q-VERDICT1 (draft OTGW-field-data/_comms/q_verdict1_q_start1_drafts_2026-12-07.md). No code change before his answer is recorded in the register.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Sergeant D's answer to Q-VERDICT1 is recorded as a register entry (number cited) before any code change
- [ ] #2 If the answer changes behaviour: a host test on the real satCycleApplyEndOfCycle path fails on the old code and passes on the fix (CONT plus heating-off plus OVERSHOOT tail)
- [ ] #3 If the answer is B (keep as now): the task is closed with the entry number and no code change
<!-- AC:END -->
