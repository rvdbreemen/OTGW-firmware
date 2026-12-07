---
id: TASK-1540
title: >-
  SAT heat-pump compressor limits (OD-1): how to treat minimum on/off time and
  starts per hour
status: Done
assignee: []
created_date: '2026-11-01T08:15:00Z'
updated_date: '2026-12-07T07:17:24Z'
labels:
  - sat
  - next-release
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 696000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Open decision OD-1 from docs/sat/sat-commissioning-profiles-2026-11-01.md (TASK-1412.17). Options: A) only record the limits in the commissioning record and block the heat-pump claim when unknown; B) make them SAT settings that SAT enforces (SAT behaviour, plan to Sergeant D first). Robert 2026-11-01: leave this task for now, mark next release.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Decision taken by Robert (A or B) and recorded in the task notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Triage 2026-11-02 (beta.5, origin/dev 6c41cc696) in code: decision task, deferred by Robert to the next release.

2026-11-04 Robert (interactive): moved to milestone 2.1.0, out of the 2.0.0 scope.

2026-11-04 Robert (interactive, asked again): leave for 2.1.0, no decision now. SAT keeps the fixed heat-pump 600 s minimum ON / 600 s minimum OFF (entries 197/198, TASK-1542).

2026-12-06 23:57 otgw-architect: Robert's decision, interactive 2026-12-06 23:49 (relayed by the coordinator at 23:57, no DM id): option A. Record the value in the commissioning record; block the heat-pump claim while it is unknown; no SAT behaviour change; scope decided for 2.1.0 (milestone stays 2.1.0). His exact words were not relayed beyond 'A'.

2026-12-07 00:15 otgw-architect: correction of my 00:0x note: the verbatim answer, interactive 2026-12-06 23:49 (option label picked in the question dialog, relayed verbatim by the coordinator at 00:03 from its log; no DM id), is 'A: alleen vastleggen, 2.1.0 (Aanbevolen)'.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Decision, not code. AC1: Robert chose option A of open decision OD-1 (record the heat-pump compressor limits in the commissioning record, block the heat-pump claim while they are unknown; no SAT behaviour change; 2.1.0). Verbatim answer: 'A: alleen vastleggen, 2.1.0 (Aanbevolen)', interactive 2026-12-06 23:49, relayed by the coordinator at 00:03 from its log (no DM id), quoted in the 2026-12-07 00:15 task note. Evidence: that note only; no code or record change was made by this task and none was tested. SAT keeps the fixed 600 s minimum ON and OFF (entries 197 and 198, TASK-1542). Follow-up: none; the notes name no task for the commissioning-record write-up, and the milestone stays 2.1.0.
<!-- SECTION:FINAL_SUMMARY:END -->
