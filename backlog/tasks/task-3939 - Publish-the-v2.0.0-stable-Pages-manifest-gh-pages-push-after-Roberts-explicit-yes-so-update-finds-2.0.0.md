---
id: TASK-3939
title: >-
  Publish the v2.0.0 stable Pages manifest (gh-pages push after Robert's
  explicit yes) so /update finds 2.0.0
status: To Do
assignee: []
created_date: '2026-12-29T20:48:01Z'
labels:
  - release
milestone: 2.0.1
dependencies: []
priority: high
type: task
ordinal: 3892000
workflow_history:
  - at: '2026-12-29T20:48:23Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Incident 2026-12-29: v2.0.0 was published on GitHub (latest, 11 assets, tag on release/2.x 4391a1670, publish row in ledger 2.0.0+4391a16) but the GitHub Pages stable step (ADR-321, /release-2x step 4b) was skipped. gh-pages still says 'Pages: v2.0.0-beta.1044' and channels.json has 'stable': null, so the one-click /update page (which reads channels.json) cannot find 2.0.0 while the header chip (releases API) shows it. The v2.0.0 manifest was prepared and verified locally (channels.json stable -> v2.0.0, beta stays 1044); the gh-pages push is a hard stop and waits for Robert's explicit yes by DM naming that action.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 gh-pages is pushed with the verified v2.0.0 Pages manifest (channels.json stable -> v2.0.0, beta stays 1044) after Robert's explicit yes by DM naming that push.
- [ ] #2 python -I scripts/check_pages_release.py --tag v2.0.0 --expect-app-sha256 <sha256 of the .ino.bin> --wait 900 passes.
- [ ] #3 The /update GitHub source finds 2.0.0 (channels.json stable == v2.0.0) and the header chip agrees; the live site is checked.
- [ ] #4 Release checklist and /release-2x skill carry the Pages manifest as a required gate of every stable release (incident 2026-12-29 recorded).
<!-- AC:END -->
