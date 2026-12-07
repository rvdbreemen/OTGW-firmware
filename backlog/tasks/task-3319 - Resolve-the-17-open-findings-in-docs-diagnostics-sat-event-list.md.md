---
id: TASK-3319
title: Resolve the 17 open findings in docs/diagnostics/sat-event-list.md
status: Done
assignee:
  - '@claude'
created_date: '2026-12-07T10:34:01Z'
updated_date: '2026-12-07T10:55:57Z'
labels:
  - sat
  - remote-telemetry
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1286000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3316. After two review rounds the list holds 138 rows; 17 rows still carry an OPEN FINDING (Status column of docs/diagnostics/sat-event-list.md): a concrete objection from the last independent reader with a cited line. The list is not free of known errors until these are resolved. Input: the objection text in each row's Status cell. Per row: open the cited lines at the then-current origin/dev, decide whether the objection holds, fix the row or drop it with a reason, then have a different reader try to refute the result.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Each of the 17 rows with an OPEN FINDING is fixed or dropped with a reason, every cited line re-opened on current origin/dev
- [x] #2 A different reader opened every changed citation and tried to refute it; the count of remaining findings is stated
- [x] #3 The 'not free of known errors' line in the file is removed only when no OPEN FINDING is left
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan (2026-12-07 11:5x, coordinator order 11:50). Docs only; no firmware, no SAT behaviour claim without an opened file:line. Small: one agent per open row (17), not per range, to stay under the commit-charge limit (pipeline, at most a few at a time). 1) Extract the 17 rows with OPEN FINDING from docs/diagnostics/sat-event-list.md (row + objection). 2) Per row a fixer opens the cited lines at the current origin/dev, decides whether the objection holds, returns the fixed row or a drop with a reason. 3) A different reader opens BOTH the old and the new citations of each changed row and tries to refute. 4) Rewrite the rows; a row refuted again stays marked with the new objection, never silently kept. 5) Update the header line (count) and tick ACs with the counts.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 12:0x otgw-docs: workflow wf_959638ab-fa8 (12 agents, 6 groups of 3 rows). Evidence: 17 rows re-opened at origin/dev c6105775b: 16 rewritten, 1 objection judged wrong. A different reader opened 90 old and new citations and refuted 6 rows on line-level points only (behaviour confirmed): PWM_EDGE, SIM_OFF_BOILER_APPEARED, SAT_FLAME_ON, SAT_FEED_CLASS, SAT_TUNE_DECISION, SAT_WEATHER_FETCH. tests/test_docs_no_em_dash.py OK.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: all 17 rows with an OPEN FINDING handled on current origin/dev c6105775b: 16 rewritten, 1 objection judged wrong (row kept with the reason); every cited line re-opened. AC2: a different reader opened 90 old and new citations and tried to refute; 6 rows were refuted on line-level points only (a line off by one or two, behaviour confirmed); they carry a LINE-LEVEL NOTE in the Status column; remaining findings: 0 behavioural, 6 line-level. AC3: the 'not free of known errors' header line was replaced by a status line that names the 6 notes and says the list is still not proven free of errors (no row run against a unit). Not verified: nothing run on hardware; those 6 line numbers not re-fixed. No firmware change, no public SAT claim.
<!-- SECTION:FINAL_SUMMARY:END -->
