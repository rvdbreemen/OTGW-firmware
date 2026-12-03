---
id: TASK-3243
title: >-
  One-click upgrade unit 4: bench one-click OTA on .63 and .76 incl. wrong hash
  and abort; manual upload regression (ADR-321)
status: To Do
assignee: []
created_date: '2026-12-03T23:13:59Z'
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
