---
id: TASK-3220
title: >-
  flash_otgw.bat: esptool download extraction fails under a PowerShell 7
  PSModulePath and reports a misleading error (also in beta.504)
status: To Do
assignee: []
created_date: '2026-12-03T15:13:00Z'
labels:
  - bug
milestone: 2.1.0
dependencies: []
ordinal: 1225000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench-tester retest 2026-12-03 (OTGW-field-data/bench-63/2026-12-03_layout_migration/retest/). When flash_otgw.bat is started from a PowerShell 7 window and has to download esptool, the 'powershell -NoProfile ... Expand-Archive' call (flash_otgw.bat lines 150-152 at 12779e4) inherits the pwsh 7 PSModulePath, loads the wrong module and fails with 'Cannot find an overload for ExtractToDirectory ... argument count: 3'. The exit code stays 0 and the .bat prints the misleading '[ERROR] Extracted archive did not contain esptool.exe'. The .bat already clears PSModulePath for another step (lines ~637-660). Scripts only: NOT part of beta.522, no push today. Options: (a) set PSModulePath= before the Expand-Archive call (same as the other steps); (b) use the 2-argument ExtractToDirectory. Recommendation: (a), one line, same pattern as the existing call.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test sets a pwsh 7 style PSModulePath and runs the extract step of the real flash_otgw.bat: red on the old .bat (extraction fails, misleading error), green after the fix (esptool.exe extracted)
- [ ] #2 The extract step also checks the powershell exit code so a failed Expand-Archive says 'Could not extract esptool zip' and not 'did not contain esptool.exe'
- [ ] #3 The test lives in the existing bat test file (tests/test_flash_otgw_bat_layout.py) and python scripts/run_tests.py shows no new FAIL
<!-- AC:END -->
