---
id: TASK-3148
title: >-
  SAT: remove the dead MM=T-in-PWM code after the TASK-3143 beta
  (satPwmAtMaxDuty, _pwm_mmRelease, SAT_MM_T, SAT_PWM_MM_RELEASE_DUTY,
  satReportedModulation)
status: To Do
assignee: []
created_date: '2026-11-28T02:29:00Z'
updated_date: '2026-12-23T06:45:00Z'
labels:
  - sat
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1191000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3143 (lane-poc-mm f1839f8dc). After TASK-3143 the control tick never sends MM=T in PWM and current_modulation is no longer overridden with 100, so these helpers have no caller in the PWM path: satPwmAtMaxDuty (SATcontrol.ino ~1240), _pwm_mmRelease and SAT_PWM_MM_RELEASE_DUTY, SAT_MM_T in the tick MM branch and the mmTxt T branch (~8914), satReportedModulation (~756). Keep: the hand-back MM=T (entry 47, satDisable and restart), _pwm_atMaxDuty and satPwmInMaxDutyRange (still feed the heating-failure atMax input). Remove the code and the host tests that only pin the removed helpers. Do it only after the Saturday bridge beta with TASK-3143 has run on units; entry 505 (continuous MM=T or the configured value) may still change what satSendMM needs, so wait for Q-3143a before deleting the MM=T branch of satSendMM.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 No caller of the removed helpers remains (grep) and the firmware compiles (esp32-combo build by otgw-dev)
- [ ] #2 Host tests that pinned the removed helpers are removed or rewritten; the SAT suite and tests/test_sat_mm_pwm_zero_3143.py stay green
- [ ] #3 Hand-back MM=T (entry 47) still sent once: tests/test_sat_disable_handback.py and the loop integration test green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-28 otgw-poc-dev: Sergeant D answered Q-3143a with A (entry 514): continuous keeps the configured maximum, MM=T only at the hand-back, PWM MM=0. Hand-back checked at lane-poc-mm f1839f8dc: satSendRelease() SATcontrol.ino:882-888 queues the literal MM=T (line 885), not through satSendMM. So the MM=T branch of satSendMM (SAT_MM_T at :770, mmTxt T at ~8914) can go; satSendRelease and its tests (test_sat_disable_handback.py) stay. Entry 505 wait is over.

2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

2026-12-23: code for this task exists on the local branch lane/sat-ctl (2c5b420ad, 2026-12-15; branch tip bfe877145). Not landed, not checked against today's dev. No status change.
<!-- SECTION:NOTES:END -->
