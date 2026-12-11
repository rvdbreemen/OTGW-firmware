---
id: TASK-3399
title: >-
  In-app GitHub flow real-path check on the first release pair N to N+1 carrying
  TASK-3384
status: To Do
assignee:
  - '@otgw-webui'
created_date: '2026-12-11T00:04:10Z'
labels:
  - release-gate
  - webui
milestone: 2.0.0
dependencies:
  - TASK-3384
priority: medium
ordinal: 1327000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3384 AC5 part 5b, proposed by otgw-webui on 2026-12-11; the waiver of 5b for the push is put to Robert by the coordinator. TASK-3384 changes what /update shows while it waits after the settle countdown. update.html is compiled into the firmware and the browser runs the page the unit serves, so the new page is only exercised on hardware when a unit that already runs a build with the change updates to the next build. The first bench run of 013fe77 on .76 was driven by the old page. The file chooser path gets its hardware proof in TASK-3384 AC5 part 5a, after the rebase and rebuild. The in-app GitHub flow (ADR-321: manifest and images from GitHub Pages, SHA-256 checked in the browser, then the same go() as the chooser) can only be proven on a published pair: release N that carries the change, then release N+1 on Pages. Both sources share waitMain and doSettle in update.html, and update-github-source, update-github-ui and update-wait-text-3384 cover the wiring against stubs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Release N (the first published build that contains the TASK-3384 page change) and release N+1 are both on GitHub Pages; their tags and githashes are quoted in the build ledger
- [ ] #2 On a unit that runs release N, the in-app flow (Look for a newer release, Install) updates it to N+1: the happy path is unchanged and ends with a hash-check match and fs_hash equal to the githash of N+1
- [ ] #3 The status line of the page is sampled from the driver side every 500 ms with timestamps during the run, and the texts seen in order are in the build ledger, including whether 'Waiting for the unit to answer...' appeared
- [ ] #4 A 1 Hz GET /api/v2/device/info trace from before pressing Install until 100 s after the unit is back, and one idle GET /api/v2/debug/restgate read afterwards, are saved next to the ledger line
<!-- AC:END -->
