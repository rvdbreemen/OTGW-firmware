---
id: TASK-3219
title: >-
  flash_otgw --migrate: settings restore waits for a settled unit, retries the
  upload and verifies before reboot
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-03T13:18:00Z'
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
- [ ] #1 Readiness: device/info 200 on 3 polls 5 s apart with non-decreasing uptime before the first upload (sh and bat)
- [ ] #2 Upload retries with backoff on curl error, 5xx and 409; the error text prints curl exit, HTTP code and the exact hand command
- [ ] #3 settings.ini is read back and compared before /ReBoot; a mismatch re-uploads
- [ ] #4 Host tests: a fake unit that resets or answers 503/409 first, and one that drops the file after the first reboot, red on origin/dev scripts and green on the fix
<!-- AC:END -->
