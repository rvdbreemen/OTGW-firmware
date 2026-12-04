---
id: TASK-3219
title: >-
  flash_otgw --migrate: settings restore waits for a settled unit, retries the
  upload and verifies before reboot
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T13:18:00Z'
updated_date: '2026-12-04T22:26:00Z'
labels:
  - firmware
  - tooling
milestone: 2.0.0
dependencies: []
ordinal: 1224000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench .63 2026-12-03 (OTGW-field-data/bench-63/2026-12-03_layout_migration stepA/stepB): right after 'Unit is back' the settings.ini upload failed once (stepB) and once reported success but the unit came up with defaults (stepA). The restore path (flash_otgw.sh:386-411, flash_otgw.bat :migrate_restore) takes one device/info 200 as readiness, uploads once without retry, discards the HTTP code and compares only after the reboot.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Readiness: device/info 200 on 3 polls 5 s apart with non-decreasing uptime before the first upload (sh and bat)
- [x] #2 Upload retries with backoff on curl error, 5xx and 409; the error text prints curl exit, HTTP code and the exact hand command
- [x] #3 settings.ini is read back and compared before /ReBoot; a mismatch re-uploads
- [x] #4 Host tests: a fake unit that resets or answers 503/409 first, and one that drops the file after the first reboot, red on origin/dev scripts and green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-03 19:1x otgw-dev, evidence per AC from host tests (tests/test_flash_migrate_restore_retry.py, fake unit over HTTP, real scripts). OLD = flash_otgw.sh/.bat at 917e16107 (before 7a73a2cab). FIX = origin/dev. FIX: 12 of 12 tests OK (sh 7, bat 5), tests/test_migrate_keep_list.py 7 of 7 OK. OLD bat: baseline passes, 4 red (503 retried, defaults after reboot, flapping unit, hand command). OLD sh: cannot run unmodified on this Git-Bash (two environment faults that the fix also removed: ':' of host:port in the backup folder name, native curl needs cygpath -m for upload=@path); with only those two edits applied to the old copy: baseline passes, 6 red (503, 409, cut by reset, loses file after reboot, flapping unit, hand command). Flapping scenario changed in this commit: each extra boot of the unit now rewrites the defaults (before, the old script passed it, so it proved nothing); the test now also exists for the bat. The reason a fresh filesystem needs several boots on the real unit is UNVERIFIED (INFER); the fix does not depend on it.

Bench-tester 2026-12-03, bench evidence for the 12779e4 package (flash_otgw.bat only; the .sh refuses Git Bash and was not run). .63 retest (bench-63/2026-12-03_layout_migration/retest): step A on beta.504 and step B restore held, settings diff empty, OTA bootcount 3 to 5, 10 min watch clean. .76 (bench-76/2026-12-03_layout_migration_12779e4/flash.log): migrate from safeboot2 to safeboot3 over USB, 'Unit is back and settled', 'Settings restored and verified (every saved key is back with the same value)' at the first attempt, 215 keys, diff vs before empty. Shown on the bench: the restore and the read-back compare work at the first attempt on two units. NOT shown on the bench: the 3 polls 5 s apart with non-decreasing uptime (the log has no poll lines), the retry on curl error, 5xx and 409 (never needed), the re-upload on a mismatch, and the .sh path. So no AC ticked from the bench side; AC#4 host tests are otgw-dev's.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 readiness (3 device/info polls, 5 s apart, same bootcount before the first upload; sh and bat): flapping scenario red on old sh and old bat, green on fix (12/12). Deviation from the AC text: the settled check compares bootcount, not uptime (flash_otgw.sh:387-410). AC2 retry with backoff on curl error, 5xx and 409, error text with curl exit, HTTP code and hand command: scenarios reset, 503, 409, always_503 red on old sh, green on fix; 503 and always_503 red on old bat, green on fix. AC3 read-back before /ReBoot and re-upload on mismatch: loses_file red on old sh and bat, green on fix. AC4 host tests with a fake unit that resets or answers 503/409 and one that drops the file: done, numbers above. Bench (otgw-bench-tester, coordinator report 2026-12-03 19:00): .bat on .63 and .76, restore + read-back first try; the bench did NOT exercise the 3 polls, retries or re-upload, and not the .sh. NOT verified: .sh on Linux or macOS (host tests ran on Git-Bash on Windows only), other Windows set-ups, pwsh7 (TASK-3220), the root cause of the first-boot behaviour on the real unit.
<!-- SECTION:FINAL_SUMMARY:END -->
