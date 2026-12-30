---
id: TASK-3950
title: >-
  USB-serial floods with '__digitalWrite(): IO 11 is not set as GPIO' (~300
  lines/s) on LOLIN S3 Mini + DIYLESS Master shield, boardmode 4 (GH #754)
status: To Do
assignee: []
created_date: '2026-12-30 12:16'
updated_date: '2026-12-30T12:20:00Z'
labels:
  - bug
milestone: m-4
dependencies: []
references:
  - 'https://github.com/rvdbreemen/OTGW-firmware/issues/754'
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Crash-Evans report on v2.0.1+758d44b (LOLIN S3 Mini + DIYLESS Master shield, boardmode 4 master-only; BlueFlame acknowledged with comment 8220277908). GH #754: the USB-serial output fills with '__digitalWrite(): IO 11 is not set as GPIO' at about 300 lines/s, starting 112 s after boot; not present in beta.698. The gateway keeps working. Suspected: GPIO 11 is configured as the DIYLESS slave output in boards.h (verify in the code). Source: https://github.com/rvdbreemen/OTGW-firmware/issues/754
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Reproduce or explain the '__digitalWrite(): IO 11 is not set as GPIO' line rate on a boardmode 4 build (code path or bench unit).
- [ ] #2 The GPIO 11 output is not driven on a board configuration where it is not a GPIO (DIYLESS slave output on boardmode 4), or the board mode selection no longer enables it.
- [ ] #3 A test or code check proves the old build logs the line and the fix does not; evaluate.py --quick green.
<!-- AC:END -->
