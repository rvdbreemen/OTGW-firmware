---
id: TASK-3331
title: >-
  Pre-push check for orphaned test references: a src commit that removes or
  renames an identifier a test still uses
status: To Do
assignee: []
created_date: '2026-12-09T06:03:13Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1296000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: OTGW-field-data/_retro/2026-12-09.md finding 1 (host tests left red by src commits, found days later by sweeps; 6 repair commits in 48 h: 4e27421ab, 7787f27f0, 08afbd1a3, 24f76fcc9, 8286de3dd, 285eacd62). Example: commit 90b748952 (TASK-3284, 5 Dec) removed SAT_L3 and left tests/test_sat_consumption.py, tests/webui/sat-hot-water-one-card.test.mjs and tests/webui/sat-target-not-in-settings.test.mjs red for about 2 days; .githooks/pre-push runs only the task-id and bump checks. Proposal: scripts/check_orphaned_test_refs.py, called from .githooks/pre-push on the pushed commits that touch src/: take the identifiers (6 or more characters, for example SAT_L3, sendApiBusyLowHeap) that a commit removes or renames, search tests/ and test/host/ at the pushed tip, print the files that still use them. WARN for the first week, then refuse unless the same range also touches that test file. A token length floor and an allow-list file limit false positives. Scope: coordinator-own tool and hook. No implementation in this task creation.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Red on 90b748952: the check names tests/test_sat_consumption.py, tests/webui/sat-hot-water-one-card.test.mjs and tests/webui/sat-target-not-in-settings.test.mjs
- [ ] #2 Green on 285eacd62 (the repair commit): the check passes
- [ ] #3 A host test runs the real script on a temporary git repository: red when a commit removes an identifier a test still uses, green when the same range also fixes the test; run output quoted
- [ ] #4 pre-push calls the script; first week it only warns (the switch to refuse is a dated line in the script and the task notes); an allow-list file exists and is documented
<!-- AC:END -->
