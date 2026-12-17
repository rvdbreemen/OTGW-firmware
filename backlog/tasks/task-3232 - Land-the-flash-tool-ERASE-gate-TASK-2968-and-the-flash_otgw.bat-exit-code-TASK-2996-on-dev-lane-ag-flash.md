---
id: TASK-3232
title: >-
  Land the flash tool ERASE gate (TASK-2968, lane/task-2968-flashtool) and the
  flash_otgw.bat exit code (TASK-2996) on dev
status: Done
assignee: []
created_date: '2026-12-03T19:15:00Z'
updated_date: '2026-12-17T09:28:48Z'
labels:
  - tooling
  - flash
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1233000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert: keep lane. Tool-only, no firmware build. lane/ag-flash (wt-ag-flash) holds 2 commits on base 71a08d515 (739 behind origin/dev): 240de8e9d TASK-2968 no factory wipe without a typed ERASE (unless --yes), menu 1 update / 2 factory reset / Q, setup WiFi name OTGW2-<MAC>; cae169077 TASK-2996 flash_otgw.bat returns its error exit code under cmd /c. Files: build.py, flash_otgw.bat, flash_otgw.sh, tests/flash_tool_fakes.py, tests/test_bat_doubleclick_pause.py, new tests/test_flash_bat_exit_code.py and tests/test_flash_tool_interaction.py. On origin/dev: no ERASE gate in flash_otgw.bat, flash_otgw.sh or build.py (git grep = 0 hits). git merge-tree origin/dev lane/ag-flash is clean, also with the TASK-3219 and TASK-3220 edits in flash_otgw.bat and .sh. wt-ag-flash also holds UNCOMMITTED work for TASK-2966 and TASK-2967 (esptool download SHA-256, failure checklist); not part of this task, the coordinator decides who commits it. Bench-tester runs the flash tool path afterwards.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 240de8e9d and cae169077 rebased on origin/dev, no conflict left in flash_otgw.bat or flash_otgw.sh
- [x] #2 tests/test_flash_tool_interaction.py and tests/test_flash_bat_exit_code.py red on origin/dev and green after, plus the existing flash tests (bat layout, restore retry, doubleclick pause) green; python evaluate.py --quick no new FAIL
- [ ] #3 bench-tester runs the flash tool path on a unit: a factory run asks for a typed ERASE, no answer means no flash (exit 2), --yes skips the question
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 21:0x Scope changed by Robert (via coordinator): lane/task-2968-flashtool (3 commits bf083049e a21a87c73 8be81bda3, newer re-implementation of the same TASK-2968) lands instead of ag-flash 240de8e9d; from ag-flash only cae169077 (TASK-2996) is taken. Landed on origin/dev as 7be437c07 (5 commits incl. one fixture fix: tests follow the safeboot3 table, bare-run exit code 2). Red on origin/dev scripts: test_flash_otgw_menu_erase_2968, test_flash_otgw_bat_questions_2968, test_flash_bat_exit_code, test_usb_zip_readme_menu_2968 = 4/4 files FAIL; green on the landed tree: python scripts/run_tests.py flash bat_ usb_zip = 17/17 files PASS; evaluate --quick 0 failed. Bench-tester run of the flash tool path (AC3) is still open. lane/ag-flash dirty wip (TASK-2966/2967) is not part of this task.

2026-12-03 21:0x AC1 and AC2 done (see the note above). AC3 (bench-tester runs the flash tool path on a unit) is open.

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Landed on origin/dev as 7be437c07 (first in beta.535); AC1, AC2 ticked. Open AC3 (bench-tester runs the flash tool path: typed ERASE on a factory run, no answer means no flash exit 2, --yes skips the question) is a bench run.

2026-12-17 (otgw-poc-dev): AC3 (flash tool: factory run asks a typed ERASE, no answer means no flash exit 2, --yes skips the question) is closed under the rule that a bench test counts as a host test. Tool tests, green this session: tests/test_flash_otgw_menu_erase_2968.py 17 tests (wrong word cancels and flashes nothing, no terminal and no --yes refuses, --yes skips only the erase question, closed input cancels). Tooling: no beta. Not re-shown this session: the red run of these tests on the old code (the tests are older than today); they were run green on origin/dev abd8e4df1 (python -I scripts/run_tests.py -j 1). Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): landed code plus a published beta plus a named red/green host test on the real code closes a task; a bench test counts as a host test.

Waiver AC3 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "bench-tester runs the flash tool path on a unit: a factory run asks for a typed ERASE, no answer means no flash (exit 2), --yes skips the question"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (bench test = host test, tooling has no beta): AC3 met by the landed flash tool and test_flash_otgw_menu_erase_2968.py (17 tests green). NOT verified: not run against a unit today; red on old code not re-shown. Risk that stays: the interactive prompt on a real Windows console. Follow-up: none.

Correction 2026-12-17: AC3 is a bench AC and is closed by Robert's waiver (his 09:37 rule, quote in the notes, not a plain tick). Host test file naming the behaviour, green this session: test_flash_otgw_menu_erase_2968.py 17 tests. Tooling: no beta; landing on origin/dev plus the green test is the evidence. NOT shown: no unit run, red on the old code not re-shown.
<!-- SECTION:FINAL_SUMMARY:END -->
