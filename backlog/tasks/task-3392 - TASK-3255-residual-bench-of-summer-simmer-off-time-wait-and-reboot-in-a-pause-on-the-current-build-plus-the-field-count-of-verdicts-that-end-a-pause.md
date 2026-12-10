---
id: TASK-3392
title: >-
  TASK-3255 residual: bench of summer simmer, off-time wait and reboot in a
  pause on the current build, plus the field count of verdicts that end a pause
status: To Do
assignee: []
created_date: '2026-12-10T22:10:04Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1324000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3255 (SAT PWM pauses through a full heating-off and resumes after its off time; ADR-323 Accepted, release 2.0.0). TASK-3255 was closed by Robert's words 'Push taak TASK-3255 naar done, zodra het kan.' (interactive 23:08, relayed by the coordinator) with AC7 not met. This task keeps the open part alive under Robert's decision that the high SAT tasks gate stable (2026-12-10 22:35, 'SAT-taken wel gating'). Open bench items, from the TASK-3255 notes: on .76 beta.540+1afa098 only the cold cutoff with a 140 s flame and a reboot inside a pause were shown; NOT shown: summer simmer, the off-time wait (that run had duty 1.00 and pwm_off 0 s), OT-link-lost-after-pause, flash writes counted per heating-off (only flag polling). Finding: with a flame of 180 s or more at the pause, the flame-off verdict 'cycle underheat_pwm' runs satCycleApplyEndOfCycle (SATcycles.ino:1036-1047) 70 ms after the pause and switches to continuous, which is 5.1.0 behaviour per the architect's read; skipping that verdict needs Sergeant D (Q-PWMPAUSE1b). The field count of how often that verdict ends a pause is written in the TASK-3255 notes (otgw-architect, 2026-12-04 19:3x).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Bench by otgw-bench-tester on the current build (githash and ledger line quoted): summer simmer pause, the off-time wait with a duty below 1.00 and pwm_off above 0 s (the earlier run had duty 1.00 and pwm_off 0 s), and a reboot inside a pause; narration and /sat_pwm_state.json quoted for each
- [ ] #2 Same build: the OT-link-lost-after-pause case and the flash writes counted per heating-off from the device, not only by polling the flag
- [ ] #3 Field count on real-boiler captures (not bench or simulation data), method as in the TASK-3255 notes: per pause the burn before it, keep burns of 180 s or more, the cycle verdict at the flame-off (UNDERHEAT_PWM against the others), whether 'Control mode: continuous (the last PWM cycle stayed under the setpoint, PWM ended)' follows within 1 s, and the tail cross-check; the decision line and the noise floor are written down before the count; unit-hours and number of pauses are quoted
- [ ] #4 Q-PWMPAUSE1b goes to Sergeant D through BlueFlame, one question per message, only if the count passes the decision line; his answer is recorded in the register before any code, and a task for a behaviour change follows only from it
<!-- AC:END -->
