---
id: TASK-3232
title: >-
  Land the flash tool ERASE gate (TASK-2968) and the flash_otgw.bat exit code
  (TASK-2996) on dev (lane/ag-flash)
status: To Do
assignee: []
created_date: '2026-12-03T19:15:00Z'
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
- [ ] #1 240de8e9d and cae169077 rebased on origin/dev, no conflict left in flash_otgw.bat or flash_otgw.sh
- [ ] #2 tests/test_flash_tool_interaction.py and tests/test_flash_bat_exit_code.py red on origin/dev and green after, plus the existing flash tests (bat layout, restore retry, doubleclick pause) green; python evaluate.py --quick no new FAIL
- [ ] #3 bench-tester runs the flash tool path on a unit: a factory run asks for a typed ERASE, no answer means no flash (exit 2), --yes skips the question
<!-- AC:END -->
