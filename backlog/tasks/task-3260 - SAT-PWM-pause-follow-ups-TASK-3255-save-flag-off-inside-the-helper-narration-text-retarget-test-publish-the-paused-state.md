---
id: TASK-3260
title: >-
  SAT PWM pause follow-ups (TASK-3255): save flag off inside the helper,
  narration text, retarget test, publish the paused state
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-04T18:10:00Z'
updated_date: '2026-12-04T18:22:00Z'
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
<!-- SECTION:NOTES:END -->
