---
id: TASK-3260
title: >-
  SAT PWM pause follow-ups (TASK-3255): save flag off inside the helper,
  narration text, retarget test, publish the paused state
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T18:10:00Z'
updated_date: '2026-12-06T22:25:26Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1246000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the architect read of TASK-3255 at 1afa098b8. L1: call satSavePwmEnabled(false) inside satPwmPauseOnHeaterOff (window: OT link lost right after a pause leaves the flag at 1, a later restart resumes PWM against entry 594; same class existed before). L2: narration text at SATcontrol/SATcycles near lines 1839 and 1862 for the entry-pending case. T2: retarget tests/test_sat_pwm_exit_resets_3151.py test_the_heater_off_branch_resets, it no longer guards the PWM case. O1: the published mode stays PWM during a full heating-off, there is no paused field in MQTT or UI: docs or UI follow-up. Needs its own bump and bench; after TASK-3258.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 19:33 otgw-dev (coordinator order 19:26): add V1: one host test that documents the actual behaviour, a pause after a burn of at least 200 s with an underheat tail (flow 3 C under the request) ends with mode 1 and saved flag 0 (the end-of-cycle verdict path, SATcycles.ino:1036-1047, as 5.1.0 pwm.py:298-306); the stub boiler in tests/sat_loop_driver.inc did not produce that tail in a first try (loadk 3 to 8, outside -5 to 12, flame 300 s: no verdict), the driver needs a tail that stays 3 C under the request. Optional guard (skip the verdict when the flame-off is caused by the pause) only after Sergeant D decides, Q-PWMPAUSE1b. Bench finding that led to this: TASK-3255 notes.

2026-12-04 21:2x otgw-dev: BENCH (bench-tester via coordinator, .76, beta.544 sha256 d4ad7f19, ledger _builds/2.0.0-beta.544.md): V1 PASS (240 s flame in PWM, pause, 'Flame off: cycle underheat_pwm, 240s', SATMODE 2->1, continuous, flag 0, reboot -> 'Restart: saved PWM flag off, continuous'). L2 PASS ('PWM paused (heating off), the first ON phase follows when heating is back', flag 0). L1: flag {pwm:0} first seen 20:43:47.760, narration 20:43:47.763, same poll window (~0.15 s); finer timing NOT shown on the bench, old code not run there; the proof of L1 is the host test red on c2be8e028 / green on the fix. Missing 'Restart: saved PWM flag, PWM resumed' line in the L2 capture: the line is emitted by satRestoreControlMode() (SATcontrol.ino:4171) from satInit() (:6515) at boot through satNarrate_P (DebugTf telnet + WS event), before a telnet client is attached; SATTICK mode=2 shows the restore worked. Expected, not a defect. Rebased over tests-only origin/dev ac91f52ec: git diff 780e74c1c HEAD -- src is empty.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 9e7e36def and 06c9f393b (bench) in beta.558; task has no AC checkboxes. Commits: 9e7e36def, 06c9f393b. Earliest beta tag: v2.0.0-beta.558. Reason: Follow-up items L1, L2, V1 merged and benched; optional guard is a separate Sergeant D decision. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
