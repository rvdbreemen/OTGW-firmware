---
id: TASK-3220
title: >-
  flash_otgw.bat: esptool download extraction fails under a PowerShell 7
  PSModulePath and reports a misleading error (also in beta.504)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T15:13:00Z'
updated_date: '2026-12-03T18:25:00Z'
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
- [x] #1 A host test sets a pwsh 7 style PSModulePath and runs the extract step of the real flash_otgw.bat: red on the old .bat (extraction fails, misleading error), green after the fix (esptool.exe extracted)
- [x] #2 The extract step also checks the powershell exit code so a failed Expand-Archive says 'Could not extract esptool zip' and not 'did not contain esptool.exe'
- [x] #3 The test lives in the existing bat test file (tests/test_flash_otgw_bat_layout.py) and python scripts/run_tests.py shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 19:5x otgw-dev. Fix in flash_otgw.bat (extract step, ~line 150): set PSModulePath= (same idiom as :compare_settings) and Expand-Archive -ErrorAction Stop inside try/catch with exit 1, so the errorlevel check that already follows says 'Could not extract esptool zip'. Tests in tests/test_flash_otgw_bat_layout.py class BatEsptoolExtract run the REAL extract region of the bat (cut from 'Extracting esptool' to 'esptool installed') in a harness under cmd: (1) good zip under the PowerShell 7 PSModulePath of this machine (pwsh -Command $env:PSModulePath), (2) a zip with one good entry and one entry Windows cannot create (esptool-win64/bad:name.txt): Expand-Archive reports a non-terminating error and leaves the exit code at 0 (measured: errorlevel=0 on the old step). OLD (origin/dev flash_otgw.bat via OTGW_FLASH_BAT): both red; the old output for (2) is '[ERROR] Extracted archive did not contain esptool.exe' next to the ExpandArchiveHelper error. FIX: both green; run_tests.py: bat_layout 5, restore_retry 12, keep_list 7, partition_mirrors 8, all PASS. Note: on this machine even a python-side env without PSModulePath still loaded the PowerShell 7 Archive module (the machine/user environment carries it), so a 'default path' test is not reproducible here and was dropped.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: pwsh7-PSModulePath test red on old bat, green on fix (3.2 s / 3.5 s runs, real extract region). AC2: the invalid-entry zip leaves errorlevel 0 on the old step and prints 'did not contain esptool.exe'; on the fix the output says 'Could not extract esptool zip' and the bat stops (exit 1). AC3: tests live in tests/test_flash_otgw_bat_layout.py; python scripts/run_tests.py on the four related files: 4 of 4 PASS. NOT verified: a real download of esptool from GitHub in a real pwsh 7 window (the zip is built locally, the download step is not part of the test), Windows PowerShell on other machines, Windows 10 without pwsh 7 (the clearing is a no-op there), the full run_tests.py suite (only the four related files ran).
<!-- SECTION:FINAL_SUMMARY:END -->
