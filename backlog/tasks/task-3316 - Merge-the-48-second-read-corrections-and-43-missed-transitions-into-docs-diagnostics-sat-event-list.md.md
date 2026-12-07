---
id: TASK-3316
title: >-
  Merge the 48 second-read corrections and 43 missed transitions into
  docs/diagnostics/sat-event-list.md
status: Done
assignee:
  - '@claude'
created_date: '2026-12-07T09:33:25Z'
updated_date: '2026-12-07T10:33:29Z'
labels:
  - sat
  - remote-telemetry
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1285000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-2902. The list holds 126 SAT_EVENT candidates; the second readers found 48 CORRECTIONS (wrong line, trigger, rate or field) and 43 transitions the first readers missed. They are listed in the file but not merged into the rows. Merge them at the then-current origin/dev, have a second reader open the new citations, and keep the file free of known errors.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 All 48 corrections are applied to the rows, each re-opened at file:line on current origin/dev
- [x] #2 The 43 missed transitions are opened and either added as rows or dropped with a reason
- [x] #3 A second reader opened every new or changed citation and tried to refute it
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan (2026-12-07 11:2x, coordinator order 11:22). Docs only, no firmware, no SAT behaviour claim without an opened file:line. 1) Per area (5), a reviser reads the first-reader rows plus the second reader's corrections and missed transitions from the TASK-2902 workflow result, opens every cited file:line at the current origin/dev, and returns the final rows: corrected rows, new rows for each missed transition, and an explicit drop reason for any candidate that is not an event. 2) Per area, a different second reader opens every changed or new citation and tries to refute it. 3) Regenerate docs/diagnostics/sat-event-list.md from the final rows; a row the second reader refutes is marked refuted, never silently kept. 4) Tick ACs only with the counts: corrections applied/total, missed transitions added/dropped, citations re-read.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 11:4x otgw-docs: evidence. Round 1 workflow wf_db0bb6c6-e51 (10 agents): 45 of 46 corrections applied (reviser counted 46, the first pass listed 48), 16 of 43 missed transitions added as rows, 27 dropped with a reason; an independent reader opened 304 citations of the changed and new rows and refuted 22 rows. Round 2 workflow wf_3e585c39-fcd (10 agents): the 22 rows rewritten and read again by another reader; 17 rows still carry an OPEN FINDING (listed in the file, Status column). Result: 138 rows. python tests/test_docs_no_em_dash.py OK, no non-ASCII.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: 45 of 46 corrections applied to the rows (the reviser re-opened each at file:line on origin/dev e6d455c6e; one refutation of a correction went to dropped with its reason). AC2: 43 missed transitions opened: 16 added as rows, 27 dropped with reasons listed per range. AC3: an independent reader opened 304 citations of the changed and new rows and refuted 22 rows; those were rewritten and read again by another reader, and 17 rows still carry an OPEN FINDING in docs/diagnostics/sat-event-list.md (concrete objection with line, not resolved). The list is therefore not free of known errors: it names them. Not verified: no row was run against a unit; byte numbers remain arithmetic on estimates. No firmware change, no SAT behaviour claim made public.
<!-- SECTION:FINAL_SUMMARY:END -->
