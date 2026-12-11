---
id: TASK-3311
title: >-
  SAT: the end-of-cycle OVERSHOOT verdict switches continuous to PWM during a
  heating-off (cold cutoff, summer, valves closed), which entries 410/417 forbid
  for the live rules (Q-VERDICT1)
status: In Progress
assignee:
  - sat-verdict
created_date: '2026-12-07T06:50:44Z'
updated_date: '2026-12-11T22:22:22Z'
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
- [x] #3 Answer to Q-VERDICT1 is entry 604 (verdict kept, flame seconds after heating-off ignored); the keep-as-now branch does not apply.
- [ ] #4 Answer C is implemented as in register entry 604: the verdict ignores the flame seconds after the heating-off; the plan fixes the start edge and the end edge (put to Sergeant D through BlueFlame if the edge changes behaviour); host test on the real classifier and satCycleApplyEndOfCycle: a real overshoot before the heating-off still switches to PWM, a burn whose high flow comes only after the heating-off does not, red on the old code and green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 (otgw-docs): Sergeant D answered Q-VERDICT1 with option C ('my answer is C', Discord 1579608903195431033, 21:21:50 UTC, a reply to part 1/3 of our batch, so unambiguous). Recorded as register entry 604 (private register OTGW-sat-decisions, pushed as a97f3a6, with entry 606 correcting our Q3 post).

Option C as posted: keep the end-of-cycle overshoot verdict, but ignore the flame seconds after the heating-off when judging the cycle. A real overshoot before the cutoff still switches to PWM; the false one does not. Entry 604 settles it as a deliberate exception to entry 55 (classifier follows thermo-nova) for the cycle that ends with heating switched off; entries 426, 18 and 36 agree, 232 and 472 are not touched.

Open and NOT his words: the start edge and the end edge of 'the flame seconds after the heating-off' (our reading: from the first control tick that sends the heating-off, CS=10 or CH=0, until the end of the burn, left out of the tail the percentiles are computed from; what is judged when nothing is left of the tail is not asked). The release (2.0.0 or 2.1.0) is not stated by him; the milestone 2.0.0 on this task is the architect's advice, not a decision. Code today: SATcycles.ino:961 tests ctrlErrP90 >= fPwmSwitchMargin first with no heating-off test; satCycleApplyEndOfCycle at :1030-1045 (origin/dev 6dccf96ee). No code before the plan fixes the edges. Duplicate TASK-3327 (created by mistake in a lane, never pushed) was dropped in favour of this task.

2026-12-09 (otgw-docs): Robert set the release for the Q-VERDICT1 answer: '2.0.0' (Discord 1580088511653093379, 06:07 local, a reply to BlueFlame's release question for Q1). Recorded as register entry 607 (private register, pushed as 7311f77); read as the release for entry 604 only, our interpretation of a bare answer. The milestone 2.0.0 of this task now stands on that answer, not only on the architect's advice. Still open: the start edge and end edge of the ignored flame seconds (entry 604).

Implementer note 2026-12-10 23:2x (otgw-docs; the key option is the coordinator's and otgw-architect's reading, not a recorded decision; entry 604 not re-read for this note; lines opened on origin/dev 2ec6873be): key the ignored flame seconds of the end-of-cycle verdict on 'SAT heating off' (option B) on the three heater-off paths: cold cutoff SATcontrol.ino:8965-8968 (coldCutoff branch, satPwmPauseOnHeaterOff at :8968), summer simmer :8703-8712 (satPwmPauseOnHeaterOff at :8705), valves closed :8720-8728 (:8723). NOT on a control setpoint value of 10: SAT_MIN_SETPOINT is 10.0 (SATcontrol.ino:140) and the PWM OFF phase also returns it (SATcontrol.ino:1717-1719, 'OFF phase', entry 230), reaches finalSetpoint through satApplyPWM (:8923) and is stored as _sat_lastControlCS (:8934), so a CS=10 test would also ignore flame seconds in a plain PWM OFF phase. Reason the burn can still be classified after a PWM exit: the comment at SATcycles.ino:1034-1036 says a switch out of PWM in the middle of a burn must not make that burn an OVERSHOOT verdict; a burn can therefore end in continuous after a PWM exit, which the register entry does not ask to ignore. The start edge and the end edge stay a question for Sergeant D (AC4).

lane sat-verdict started 2026-12-11, worktree wt-sat-verdict

2026-12-11 otgw-docs, on the coordinator's order. Robert answered question 2 of 23 (TASK-3311 AC3) interactive 13:56 (the time the answer batch of questions 2 to 9 reached the coordinator; the harness gives no per-answer minute), by picking the option labelled 'A: herschrijven' in the coordinator chat (label as relayed by the coordinator). AC3 is REWRITTEN, not waived. Old AC3 text, verbatim: "If the answer is B (keep as now): the task is closed with the entry number and no code change" New AC3 text: "Answer to Q-VERDICT1 is entry 604 (verdict kept, flame seconds after heating-off ignored); the keep-as-now branch does not apply." AC3 is ticked with register entry 604 as evidence (Sergeant D's answer C to Q-VERDICT1; the release 2.0.0 stands on entry 607, both in the notes above). The keep-as-now branch (option B) was never chosen, so it does not apply. AC4 was re-added unchanged after the rewrite and stays open; numbering 1 to 4 as before. Nothing else is ticked.

2026-12-11 otgw-docs. AC4 edge decision recorded: entry 655 (Q-VERDICT1b), Robert's interactive answer of 2026-12-11 22:59 (the coordinator's stamp, relayed), option B, second by second. When SAT judges the end of a burn that ran while heating was switched off (cold cutoff, summer mode, valves closed), it leaves out only the seconds in which heating is switched off, until heating is switched on again or the flame goes off; every other second of the burn is judged; if nothing is left to judge nothing switches; the tolerance-band pause, the fault stop and the verdict of a PWM cycle are not affected. It is not Sergeant D's answer: he has not answered Q-VERDICT1b. Entry 604 stays the base (verdict kept, flame seconds after the heating-off ignored); entries 607 and 410 agree. Code today (origin/dev a89ccd838, opened by otgw-docs): not built. satCycleApplyEndOfCycle() (SATcycles.ino:1036-1049) takes the class and the PWM flag only and is called last in the flame-off handler (:1236). The class comes from _cycleClassify() (defined :914, body not read), fed with percentiles of the per-sample error flow minus fFinalSetpoint (_cycleTailSample() :976-1022, call :1179-1184), with no input about heating being off. A grep of SATcycles.ino for heating-off terms found nothing that leaves seconds out. The heating-off paths call satPwmPauseOnHeaterOff() (SATcontrol.ino:8714, :8732, :8977) and satPwmResumeAfterHeaterOff() (:8912); bodies not opened. Start edge read as the first tick that switches heating off, end edge as the tick that switches it on again or the flame off (interpretations of entry 655, not his words). Release: Robert gave no release word of his own; 2.0.0 by entry 607 for entry 604, read as an interpretation. No AC ticked, no AC text changed.
<!-- SECTION:NOTES:END -->
