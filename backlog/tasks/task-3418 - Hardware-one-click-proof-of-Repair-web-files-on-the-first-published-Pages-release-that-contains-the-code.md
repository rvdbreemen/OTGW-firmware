---
id: TASK-3418
title: >-
  Hardware one-click proof of Repair web files on the first published Pages
  release that contains the code
status: To Do
assignee: []
created_date: '2026-12-11T14:07:27Z'
updated_date: '2026-12-11T14:07:54Z'
labels:
  - release-gate
  - webui
milestone: 2.0.0
dependencies:
  - TASK-3383
priority: medium
ordinal: 1352000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3383 (Repair web files on /update, ADR-341 Accepted), asked for by the coordinator on 2026-12-11 on otgw-webui's findings. A gateway page always reads the real GitHub Pages site, so a test cannot show the real read before a release that contains the repair code is published: the first release pair is the first moment it can be shown on hardware. Same pattern as TASK-3399 (real path check of the in-app flow on the first release pair). Post-publish check, no code. Evidence by otgw-bench-tester as lines in the build ledger.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Release N, the first release on GitHub Pages that contains the Repair web files code of TASK-3383, is published; its tag and githash are quoted in the build ledger
- [ ] #2 On a bench unit that runs release N with a deliberately old filesystem (hash-check reports match=false; the way the old web files are written is chosen by otgw-bench-tester, settings saved first), the update page shows 'Repair web files (<version>)' against the real Pages manifest, Install runs only the web-files step, and it ends with hash-check match=true and fs_hash equal to the githash of N; the status texts of the page sampled every 500 ms and a 1 Hz GET /api/v2/device/info trace are saved next to the ledger line (bench line by otgw-bench-tester)
<!-- AC:END -->
