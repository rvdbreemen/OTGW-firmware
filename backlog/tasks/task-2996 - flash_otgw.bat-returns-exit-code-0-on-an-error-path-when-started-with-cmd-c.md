---
id: TASK-2996
title: flash_otgw.bat returns exit code 0 on an error path when started with cmd /c
status: Done
assignee:
  - '@claude'
created_date: '2026-11-21T06:22:00Z'
updated_date: '2026-11-27T05:21:00Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1122000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found in TASK-2965 (2026-11-21, otgw-docs). Repro on Windows: copy flash_otgw.bat into an empty folder with an empty tools\esptool\esptool.exe (no image next to it) and run cmd.exe /c ""<folder>\flash_otgw.bat"" (the PowerShell form) or cmd.exe /c <folder>\flash_otgw.bat: the tool prints '[ERROR] No merged-full bin found.' and cmd returns exit code 0. The old code (before TASK-2965) does the same. Started with call (as the TASK-2965 double-click child does) the same run returns 1. Likely cause, not verified: the exit /b 1 sits inside a parenthesised if/else block in the main flow (Step 2: locate image(s)), and cmd /c reports the last command's level instead. Effect: a script or CI step that runs flash_otgw.bat through cmd /c or PowerShell cannot see a failed flash.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test runs the real flash_otgw.bat with cmd /c on the no-image error path: red (exit 0) on the current code, green (exit 1) on the fix
- [x] #2 The double-click wait of TASK-2965 and tests/test_bat_doubleclick_pause.py still pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Cause found by probe: an 'exit /b 1' reached through 'if errorlevel 1 exit /b 1' inside the parenthesised if/else block of the main flow (Step 2: locate image(s)) returns 0 to 'cmd /c flash_otgw.bat'; the same exit at top level, reached by 'goto', returns 1. Fix: every main-flow error exit inside a block now does 'goto :otgw_fail1' / ':otgw_fail2', two labels outside every block.

RED (old script from origin/dev via OTGW_FLASH_BAT, python tests/test_flash_bat_exit_code.py): Ran 4 tests, FAILED (failures=2): like_powershell and like_cmd 'AssertionError: 0 != 1'. GREEN (fixed script): Ran 4 tests OK (also --update missing --app = 1, --migrate without --host = 2, unknown argument = 2). tests/test_bat_doubleclick_pause.py: Ran 4 tests OK, now asserting rc 1 for the flash tool under both cmd /c forms.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: tests/test_flash_bat_exit_code.py runs the real flash_otgw.bat with cmd /c on the no-image path from a temp folder with a placeholder esptool.exe: red on the old script (rc 0), green on the fix (rc 1). AC2: tests/test_bat_doubleclick_pause.py Ran 4 tests OK. Not verified: a run from a clean Windows machine or from a real double-click.
<!-- SECTION:FINAL_SUMMARY:END -->
