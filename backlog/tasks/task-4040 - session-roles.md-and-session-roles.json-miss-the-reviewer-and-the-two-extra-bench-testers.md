---
id: TASK-4040
title: >-
  session-roles.md and session-roles.json miss the reviewer and the two extra
  bench testers
status: Done
assignee:
  - '@claude-docs'
created_date: '2027-01-01T18:07:00Z'
updated_date: '2027-01-01T19:39:43Z'
field_updated_at:
  status: '2027-01-01T19:39:43.388Z'
  content: '2027-01-01T19:39:43.388Z'
labels:
  - docs
milestone: 2.0.5
dependencies: []
priority: low
workflow_history:
  - at: '2027-01-01T19:38:36Z'
    from: To Do
    status: In Progress
  - at: '2027-01-01T19:39:26Z'
    checked: {ac: [1]}
  - at: '2027-01-01T19:39:43Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 18:05: docs/guides/session-roles.md and session-roles.json miss the reviewer and the two extra bench testers (compared with roles.json). Milestone 2.x; owner Claude-docs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 session-roles.md and session-roles.json list the same roles as roles.json (reviewer and the two extra bench testers included).
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Claude-docs, AC1: otgw-reviewer, otgw-bench-unit2 and otgw-bench-63 added to session-roles.md and session-roles.json, from the role texts in roles.json. The model names in the copy were outdated for all ten roles and are now the ones in roles.json.

Evidence: a comparison of roles.json with both files (names, order, model) gave 16 differences before the change and none after it: 13 roles in the source, 13 in the JSON, 13 in the table. It is a one-off check on the workstation, not a gate, because roles.json is not in this repository.

Also in this commit: docs/process/agentic-setup.md no longer says that the copy is behind, and its row 'who updates a task' is gone, because OMP-Coordinator settled that rule on 2027-01-01. Not changed here: rules in session-roles.md that differ from the agreements of 1 January (who sends a DM, who asks for a review, handover through the coordinator); they belong to the correction round.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
session-roles.md and session-roles.json list the same 13 roles as roles.json. AC1: the comparison went from 16 differences to none.
<!-- SECTION:FINAL_SUMMARY:END -->
