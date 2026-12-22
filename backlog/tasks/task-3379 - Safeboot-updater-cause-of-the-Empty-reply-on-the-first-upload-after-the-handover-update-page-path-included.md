---
id: TASK-3379
title: >-
  Safeboot updater: cause of the Empty reply on the first upload after the
  handover (update page path included)
status: To Do
assignee: []
created_date: '2026-12-10T19:41:13Z'
updated_date: '2026-12-22T09:33:26Z'
labels:
  - safeboot
  - ota
milestone: 2.0.0
dependencies: []
ordinal: 1314000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3141 (forced Done by the 2026-12-10 backlog audit). ota_flash.py now waits for the safeboot page and retries with backoff (TASK-3141 AC2), but the cause of the 'Empty reply' on the first upload right after the handover (479 twice, 480 three times) was never reproduced or explained, and the web update page path may show the same failure. Open ACs carried over from TASK-3141: AC1 reproduce with the safeboot log or a capture, AC3 bench 5 consecutive OTA flashes on a BLE-on unit and a no-PSRAM unit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The failing sequence (handover, immediate upload) is reproduced by a host or bench test and the cause is shown with the safeboot log or a capture of the failing request, including the update page path
- [ ] #2 Bench by the bench-tester: 5 consecutive OTA flashes of the combo image on a BLE-on unit and a no-PSRAM unit complete without an Empty reply fallback and without the unit staying in safeboot longer than 60 s
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-docs: milestone 2.1.0 to 2.0.0. Robert answered "A" (DM 1584865538147090517, 2026-12-22 09:29:49 UTC, reply to 1584865090946211951) on the advice to move TASK-2032, TASK-3379 and TASK-3420. Stays To Do until no task is In Progress.
<!-- SECTION:NOTES:END -->
