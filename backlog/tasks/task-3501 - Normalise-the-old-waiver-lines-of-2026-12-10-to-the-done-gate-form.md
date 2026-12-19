---
id: TASK-3501
title: Normalise the old waiver lines of 2026-12-10 to the done-gate form
status: To Do
assignee: []
created_date: '2026-12-17T07:44:51Z'
labels:
  - process
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1407000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: the done-gate scan of 2026-12-17 (otgw-dev, read-only, coordinator order). Ten Done tasks hold waiver lines written on 2026-12-10, before the gate form existed, that scripts/check_done_gate.py rejects: 1980 (AC5), 3107 (AC1 AC4), 3119 (AC1 to AC6), 3141 (AC1 AC3), 3167 (AC4), 3168 (AC3 AC4), 3173 (AC1 to AC15), 3255 (AC7), 3276 (AC1 to AC3), 3328 (AC1 AC2). Reasons: the header reads interactive HH:MM on 2026-12-10, relayed (3173: as relayed by the coordinator) instead of interactive HH:MM, and on the same lines an inner double quote or a missing for-text. The gate is WARN and fires only on a transition to Done, so nothing is broken today; this is history cleanup so that a later scan, and the enforce switch, show 0 rejected lines. Not the same as TASK-3497 (that adds a hook for new Done transitions). Group 2 of the scan (5 dashboard tasks Done with open ACs and no waiver line at all) is a different question, asked of dashboard-builder, and is NOT in this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A scripted read-only scan lists every Done task whose Waiver AC lines are rejected by the pattern in scripts/check_done_gate.py, with the reason per line; the ten tasks named in the description are checked against it and the list is quoted in the notes
- [ ] #2 For each rejected line one form-correct line is APPENDED (header interactive HH:MM or DM id, his words copied verbatim from the old line, the for-text copied from the AC text, line ends at the closing quote); no old line is edited or deleted, no new word of Robert is added, no task is reopened, no AC is ticked
- [ ] #3 After the change the same scan shows 0 Done tasks with an open AC and no accepted waiver line among the ten; the Final Summary names what was not verified and quotes the scan output
<!-- AC:END -->
