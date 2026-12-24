---
id: TASK-3243
title: >-
  One-click upgrade unit 4: bench one-click OTA on .63 and .76 incl. wrong hash
  and abort; manual upload regression (ADR-321)
status: To Do
assignee: []
created_date: '2026-12-03T23:13:59Z'
updated_date: '2026-12-24T08:22:18Z'
field_updated_at:
  content: '2026-12-24T08:22:18.596Z'
labels: []
milestone: 2.0.0
dependencies:
  - TASK-3242
priority: medium
ordinal: 1241000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
otgw-bench-tester. One-click from a Pages test manifest on zaphod-classic-s3 (.63) and marvin-otgw32 (.76); a manifest with a wrong SHA-256; abort mid-download and mid-upload; then a manual zip upload and an ota_flash.py run; settings compared before and after.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Both units upgraded by one click, githash read back
- [ ] #2 Wrong hash refused before any upload; abort leaves the unit bootable (safeboot /info)
- [ ] #3 Manual upload and ota_flash.py still work after the change; settings unchanged
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 07:37 (architect, recorded on the coordinator's 07:35 relay): Robert, interactive 07:34 (laptop clock), on turning GitHub Pages on for ADR-321: "Pas na de bench van TASK-3243". GitHub Pages stays off. This task's bench (one-click OTA on .63 and .76, wrong-hash refusal, abort mid-download and mid-upload, manual-upload regression, settings unchanged) comes first; the coordinator then puts the Pages question to him again with this bench evidence. ADR-321 Decision 7 already requires his explicit yes for that one action; this answer is that the yes is not given yet.

2026-12-07 00:0x otgw-docs: unblocked. Pages test content is live (TASK-3240 notes): beta channel = v2.0.0-beta.558 only, partition_layout safeboot3, needs_usb_from 2.0.0-beta.522, app 2287280 B, fs 655360 B. Note for the bench: units on beta.522 or newer can take it over WiFi, older units need USB; beta.558 is the same version as the content, so a one-click on a unit already on beta.558 offers nothing newer. Robert's 2026-12-04 07:34 condition ('Pas na de bench van TASK-3243') still gates real stable releases on Pages: stable goes to Pages only after this bench passes.

Bench so far (otgw-bench-tester, 2026-12-24, .76 only): one click from 767 to 774 done, githash read back. Wrong hash refused before any upload, cancel during the download sends nothing. Manual upload of a flash zip on the same page (774 to 787) and ota_flash.py both work, 174 settings unchanged. Still open: .63, and a stop during the upload to the unit.
<!-- SECTION:NOTES:END -->
