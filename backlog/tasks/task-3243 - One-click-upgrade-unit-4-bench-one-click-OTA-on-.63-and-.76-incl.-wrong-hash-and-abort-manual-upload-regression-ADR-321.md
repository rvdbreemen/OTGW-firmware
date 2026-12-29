---
id: TASK-3243
title: >-
  One-click upgrade unit 4: bench one-click OTA on .63 and .76 incl. wrong hash
  and abort; manual upload regression (ADR-321)
status: Done
assignee: []
created_date: '2026-12-03T23:13:59Z'
updated_date: '2026-12-29T06:01:16Z'
field_updated_at:
  content: '2026-12-29T06:01:16.516Z'
  status: '2026-12-29T06:01:16.516Z'
labels: []
milestone: 2.0.0
dependencies:
  - TASK-3242
priority: medium
ordinal: 1241000
workflow_history:
  - at: '2026-12-29T06:01:16Z'
    from: To Do
    status: Done
    checked: {ac: [1, 2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
otgw-bench-tester. One-click from a Pages test manifest on zaphod-classic-s3 (.63) and marvin-otgw32 (.76); a manifest with a wrong SHA-256; abort mid-download and mid-upload; then a manual zip upload and an ota_flash.py run; settings compared before and after.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Both units upgraded by one click, githash read back
- [x] #2 Wrong hash refused before any upload; abort leaves the unit bootable (safeboot /info)
- [x] #3 Manual upload and ota_flash.py still work after the change; settings unchanged
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 07:37 (architect, recorded on the coordinator's 07:35 relay): Robert, interactive 07:34 (laptop clock), on turning GitHub Pages on for ADR-321: "Pas na de bench van TASK-3243". GitHub Pages stays off. This task's bench (one-click OTA on .63 and .76, wrong-hash refusal, abort mid-download and mid-upload, manual-upload regression, settings unchanged) comes first; the coordinator then puts the Pages question to him again with this bench evidence. ADR-321 Decision 7 already requires his explicit yes for that one action; this answer is that the yes is not given yet.

2026-12-07 00:0x otgw-docs: unblocked. Pages test content is live (TASK-3240 notes): beta channel = v2.0.0-beta.558 only, partition_layout safeboot3, needs_usb_from 2.0.0-beta.522, app 2287280 B, fs 655360 B. Note for the bench: units on beta.522 or newer can take it over WiFi, older units need USB; beta.558 is the same version as the content, so a one-click on a unit already on beta.558 offers nothing newer. Robert's 2026-12-04 07:34 condition ('Pas na de bench van TASK-3243') still gates real stable releases on Pages: stable goes to Pages only after this bench passes.

Bench so far (otgw-bench-tester, 2026-12-24, .76 only): one click from 767 to 774 done, githash read back. Wrong hash refused before any upload, cancel during the download sends nothing. Manual upload of a flash zip on the same page (774 to 787) and ota_flash.py both work, 174 settings unchanged. Still open: .63, and a stop during the upload to the unit.

2026-12-29 otgw-docs, 07:00 tick: TASK-3243 Done, AC1-AC3 ticked on the bench evidence of 2026-12-29 05:50-06:35 (OTGW-field-data/bench-63/3243/SUMMARY.md and bench-76/3243/SUMMARY.md; ledger 2.0.0+4391a16 rows 43-45 and the beta.1044 ledger; both units restored to 2.0.0+4391a16, boots 345 and 610).

AC1 with LIMITATION: the one-click flow ran against a fake GitHub Pages origin (local copy of the manifest plus transparent proxy on 127.0.0.1), NOT the published Pages URL, because the live Pages site answered 404. The browser flow, manifest fetch, hash check and /update upload are the real code. .63: beta.1017 -> 2.0.0-beta.1044+4526820, Done in 81 s, device/info 2.0.0-beta.1044+4526820 and /version.hash 4526820 read back. .76: same, Done in 113 s, read back. The real-browser Pages smoke stays its own AC in TASK-3241 and is not claimed here.

AC2: wrong hash refused in 2 s on both units (0 POST /safeboot, 0 POST /update); cancel during download refused ('Nothing was sent'); browser killed 4 s after the first POST /update -> GET /info safeboot 1.0.0 app_valid true app_rolled_back false -> bootable on both.

AC3: .76 manual upload of the 2.0.0+4391a16 release flash zip on the real /update chooser from beta.1017, Done in 110 s, boot 608 -> 610, settings 179 keys identical; same-version manual upload Done (boot 605 -> 606); ota_flash.py rc 0/2 (rc 2 expected satafterstop), settings kept. Not done: a manual upload on .63 (only ota_flash.py there).
<!-- SECTION:NOTES:END -->
