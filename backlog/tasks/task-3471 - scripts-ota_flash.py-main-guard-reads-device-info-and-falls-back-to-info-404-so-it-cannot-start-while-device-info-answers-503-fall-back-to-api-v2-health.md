---
id: TASK-3471
title: >-
  scripts/ota_flash.py main() guard reads device/info and falls back to /info
  (404), so it cannot start while device/info answers 503; fall back to
  /api/v2/health
status: To Do
assignee: []
created_date: '2026-12-16T15:01:29Z'
updated_date: '2026-12-22T12:04:34Z'
labels:
  - tooling
  - bench-finding
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1381000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The main() guard of scripts/ota_flash.py reads /api/v2/device/info and, when that fails, falls back to /info, which answers 404 on 2.x. While device/info answers 503 (the stuck state of TASK-3470 on bench unit .63) the script therefore cannot start an OTA, which is the route that recovers the unit. Make the guard fall back to /api/v2/health. Facts from the coordinator, 2026-12-16, not re-verified by the architect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 ota_flash.py starts against a unit whose device/info answers 503 and whose /api/v2/health answers 200
- [ ] #2 Test red on the old guard (503 on device/info), green on the fix; a unit that answers neither still refuses
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Related: TASK-3470. Pointer, not verified by the architect: the KennisBank holds a note of 2026-12-11 about an earlier local patch of ota_flash.py for the same 503 case (ota_flash_503.py); check whether that patch exists in the repository before writing a new one. Created by the architect on the coordinator's order, plan only. Agent: Claude (otgw-architect), 2026-12-16.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
