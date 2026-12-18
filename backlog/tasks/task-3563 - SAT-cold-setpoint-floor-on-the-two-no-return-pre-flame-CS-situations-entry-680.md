---
id: TASK-3563
title: >-
  SAT: cold setpoint floor on the two no-return pre-flame CS situations (entry
  680)
status: To Do
assignee: []
created_date: '2026-12-18T08:30:52Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1462000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Class A (SAT control behaviour). Register entry 680 (SD-AUTO-20261218-01, Q-MINSP4 option A) is a coordinator decision under the 24 h rule, open to correction by Sergeant D; if he corrects, we follow. The SAT plan step 4 (wait for his OK) is replaced by that 24 h rule decision. Scope: the two situations in SATcontrol.ino where SAT has no return temperature and the flame is not yet lit and the CS that goes out can fall below the cold setpoint (lines :1783 and :2679 on a6b057c3d; re-read at the working base). Floor = the higher of the cold setpoint and the user minimum start (entry 672 rule, interpretation 2 of entry 680). PWM OFF and fault stop keep 10. Entry 263 stays intact except when the previous CS is below the cold setpoint. No change after the flame lights. Related: TASK-3269, TASK-3453. Open: interpretation 1 of entry 680, R2, release scope.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test, red on the old code, for each of the two situations (SATcontrol.ino :1783 and :2679 on a6b057c3d, re-read at the working base): CS before the flame lights without a return temperature can fall below the cold setpoint
- [ ] #2 Same host tests green on the fix: floor = the higher of the cold setpoint and the user minimum start; PWM OFF and fault stop keep 10; entry 263 intact except previous CS below the cold setpoint; no change after the flame lights
- [ ] #3 All tests/test_sat_*.py run one at a time, python evaluate.py --quick, and the full python scripts/run_tests.py (CPU permitting); the final summary says what ran
- [ ] #4 Opus refute review that names every relevant register entry (560, 561, 592, 596, 619, 640, 672, 676, 677, 680) and reports conflicts; unnamed conflict = finding
- [ ] #5 Evidence per AC in the final summary, including what was NOT verified (bench, field)
<!-- AC:END -->
