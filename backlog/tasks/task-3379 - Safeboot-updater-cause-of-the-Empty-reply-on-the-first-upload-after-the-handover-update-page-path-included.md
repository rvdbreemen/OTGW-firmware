---
id: TASK-3379
title: >-
  Safeboot updater: cause of the Empty reply on the first upload after the
  handover (update page path included)
status: To Do
assignee: []
created_date: '2026-12-10T19:41:13Z'
updated_date: '2026-12-29T19:43:48Z'
field_updated_at:
  content: '2026-12-29T19:43:48.444Z'
labels:
  - safeboot
  - ota
milestone: m-4
dependencies: []
ordinal: 1314000
workflow_history:
  - at: '2026-12-25T23:02:38Z'
    checked: {ac: [2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3141 (forced Done by the 2026-12-10 backlog audit). ota_flash.py now waits for the safeboot page and retries with backoff (TASK-3141 AC2), but the cause of the 'Empty reply' on the first upload right after the handover (479 twice, 480 three times) was never reproduced or explained, and the web update page path may show the same failure. Open ACs carried over from TASK-3141: AC1 reproduce with the safeboot log or a capture, AC3 bench 5 consecutive OTA flashes on a BLE-on unit and a no-PSRAM unit.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The failing sequence (handover, immediate upload) is reproduced by a host or bench test and the cause is shown with the safeboot log or a capture of the failing request, including the update page path
- [x] #2 Bench by the bench-tester: 5 consecutive OTA flashes of the combo image on a BLE-on unit and a no-PSRAM unit complete without an Empty reply fallback and without the unit staying in safeboot longer than 60 s
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-docs: milestone 2.1.0 to 2.0.0. Robert answered "A" (DM 1584865538147090517, 2026-12-22 09:29:49 UTC, reply to 1584865090946211951) on the advice to move TASK-2032, TASK-3379 and TASK-3420. Stays To Do until no task is In Progress.

2026-12-25 otgw-docs, evidence opened and read back. #2, the half with Bluetooth on: 5 app updates in a row over WiFi, 5 of 5 on the first try with HTTP 200, no Empty reply, on the Original OTGW with an S3 module and PSRAM, 2.0.0-beta.895+ede7828, 22:47 to 22:56. Time in safeboot at most 23.3 to 24.2 s, limit 60 s. The scanner ran and heard 2 or 3 sensors before each update. The image was the one already on the unit. #2 stays open: 5 updates on a unit without PSRAM are not done. Also not covered: the cause (#1), the update page and the filesystem image. Evidence: OTGW-field-data/bench-63/3379ac2/run.out, ledger line of 22:57.

2026-12-26 otgw-docs, evidence opened and read back, #2 ticked at the request of the coordinator. The second half, a unit without PSRAM: OTGW32, 2.0.0-beta.895+ede7828, 2026-12-25 23:31 to 23:41, 5 app updates in a row over WiFi, 5 of 5 on the first try with HTTP 200, no Empty reply, in safeboot at most 23.4 to 23.9 s (limit 60 s). With the half of 22:47 (Bluetooth on, at most 24.2 s) both units are done.
Limits: the app image only, and it was the image that was already on the unit; the filesystem image and the update page in the browser are not covered. Open: #1, the cause. Evidence: OTGW-field-data/bench-unit2/3379/run.out, ledger line of 23:41.

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst".

moved out of 2.0.1 to keep it a minor (Robert 2026-12-29): target 2.0.2.
<!-- SECTION:NOTES:END -->
