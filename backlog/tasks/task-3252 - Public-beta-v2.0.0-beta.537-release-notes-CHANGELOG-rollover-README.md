---
id: TASK-3252
title: 'Public beta v2.0.0-beta.537: release notes, CHANGELOG rollover, README'
status: Done
assignee: []
created_date: '2026-12-04 09:25'
updated_date: '2026-12-04 09:27'
labels: []
dependencies: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Release docs for the public beta after beta.535 (candidate beta.537, builds 536 internal and 537; one change, the SAT heating curve self-tune TASK-3237). Composed by docs 2026-12-04 10:4x, push waits for the coordinator slot. Source of TASK ids: git log v2.0.0-beta.535..bed6f4138: only TASK-3237 changed firmware; other commits are tests and docs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/releases/RELEASE_NOTES_2.0.0-beta.537.md, CHANGELOG rollover and README carry beta.537
- [x] #2 No TODO, em dash or relative link in the notes
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Notes, CHANGELOG rollover and README carry beta.537. Greps for TODO, em dash and relative links: 0 hits in the notes; test_docs_no_em_dash.py and test_manual_generated.py 6 passed. Only firmware TASK since beta.535: 3237. Not run: evaluate.py --quick (docs-only). Tag and GitHub release are the coordinator's after the soak.
<!-- SECTION:FINAL_SUMMARY:END -->
