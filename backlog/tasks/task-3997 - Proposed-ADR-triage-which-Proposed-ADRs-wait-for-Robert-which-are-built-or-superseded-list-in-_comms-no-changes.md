---
id: TASK-3997
title: >-
  Proposed ADR triage: which Proposed ADRs wait for Robert, which are built or
  superseded (list in _comms, no changes)
status: Done
assignee:
  - '@claude-architect'
created_date: '2026-12-31T08:08:00Z'
updated_date: '2026-12-31T08:27:00Z'
labels:
  - adr
dependencies: []
priority: low
field_updated_at:
  status: '2026-12-31T08:14:46.377Z'
  content: '2026-12-31T08:14:46.377Z'
workflow_history:
  - at: '2026-12-31T08:14:46Z'
    from: In Progress
    status: Done
    checked: {ac: [1]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Light task for Claude-architect (2026-12-31, OMP-Coordinator): list every Proposed ADR on dev, which wait for Robert, which are already built or superseded. Output as a list in OTGW-field-data/_comms/ (no ADR changes). Assigned to Claude-architect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A list in _comms of all Proposed ADRs with status: waiting for Robert / built / superseded (with a short reason).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 09:14 otgw-architect: list written in OTGW-field-data/_comms/proposed-adr-triage-20261231.md, on dev c2842b9ef. Four ADRs are Proposed (all ADR files scanned on the status field): ADR-439 waits for Robert's answer to Q39b; ADR-313 is built and is in v2.0.0 to v2.0.2, while its bench (TASK-3215, 0 of 7) was not done and no waiver was found; ADR-354 is not built and waits for the measurements of TASK-3522; ADR-356 is not built apart from the relay at the start (TASK-3450) and depends on ADR-354. None is superseded. No ADR was changed. Read only, nothing built or measured.

2026-12-31 08:26 Q40 (ADR-313 bench/waiver) noted for after 2.0.3; do not ask Robert now.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC 1: the list is OTGW-field-data/_comms/proposed-adr-triage-20261231.md, with a status, a reason and one advice for each of the four Proposed ADRs (313, 354, 356, 439). Evidence: a scan of the status field of every ADR file on dev c2842b9ef, git grep of the tag v2.0.2 for the ADR-313 code, and the notes of TASK-3215, 3522, 3450, 3619 and 3920. No ADR changed.
<!-- SECTION:FINAL_SUMMARY:END -->
