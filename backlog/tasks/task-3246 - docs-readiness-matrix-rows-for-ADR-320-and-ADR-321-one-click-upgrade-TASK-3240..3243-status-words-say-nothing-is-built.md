---
id: TASK-3246
title: >-
  docs: readiness matrix rows for ADR-320 and ADR-321 (one-click upgrade,
  TASK-3240..3243), status words say nothing is built
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-12-03 23:41'
updated_date: '2026-12-03 23:41'
labels:
  - docs
dependencies: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Refresh rows 1, 7, 9 and 10 of docs/process/stable-2.0.0-readiness-matrix-2026-12-03.md against origin/dev 52c5de2b8: ADR-320 Proposed, ADR-321 Accepted, TASK-3240 to TASK-3243 as they are on dev. No code claims beyond what the ADR and task files say.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Rows 1, 7, 9, 10 name ADR number and status, task states with AC counts, and say Nothing is built; Pages enable stays a hard stop
- [x] #2 tests/test_docs_no_em_dash.py passes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone: 2.0.0 (CLI 1.40.0 has no milestone option). Sources opened this session: docs/adr/ADR-320 and ADR-321, task files 3240 to 3243, docs/design/oneclick-manifest-schema.md commit 52c5de2b8 (stat only).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Rows 1, 7, 9, 10 of the readiness matrix refreshed against origin/dev 52c5de2b8. Evidence: python -m pytest -q --capture=sys tests/test_docs_no_em_dash.py: 2 passed. Not verified: the cited lines restAPI.ino:4336 and settingsHelp.h:70 (taken from the ADR), the ADR measurements, the full docs test set.
<!-- SECTION:FINAL_SUMMARY:END -->
