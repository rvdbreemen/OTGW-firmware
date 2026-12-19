---
id: TASK-3593
title: >-
  Public text cleanup found by the push gate: dashes in ADR-353, an IPv4 in
  ADR-361, a local path in the TASK-3416 note
status: To Do
assignee: []
created_date: '2026-12-19T15:22:12Z'
updated_date: '2026-12-19T15:26:42Z'
labels:
  - docs
milestone: 2.0.0
dependencies: []
ordinal: 3591000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The 200-commit run of the push gate (TASK-3592, 2026-12-19) found real hits in text already on origin/dev. (1) ADR-353 has em dashes on 5 added lines (commits 62749144f and 51436b73e, around lines 168 to 171 of the file): remove them, except where a line quotes a Robert sentence verbatim, which may keep its dash by rule; the task names which lines are verbatim quotes. (2) ADR-361 line 97 has an example IPv4 address in text about the Origin header: replace it with a placeholder phrase. (3) The TASK-3416 note line 38 quotes a local scratch script path: reword it. (4) Also listed by the run, for the owners to judge: dash in task-3221 and task-3445 notes (Robert quotes), docs/reviews/2026-12-18-1x-github-issues-voorstellen.md line 52, src/OTGW-firmware/data/ds-tokens.css line 24 and src/OTGW-firmware/OTGW-firmware.h line 972 (comments). ADRs are public. Accepted ADR files are not edited by hand: use the adr-kit route the project uses for wording fixes, or note that a wording-only fix needs the architect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 No en or em dash remains in ADR-353 outside lines that quote a Robert sentence verbatim, and those lines are named in the task notes
- [ ] #2 ADR-361 and the TASK-3416 note carry no IPv4 address and no local path; python scripts/check_push_gate.py --last 400 lists none of the three
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Read the five ADR-353 lines and decide per line: verbatim quote or rewrite. 2. Fix through the architect's route for Accepted ADRs. 3. Reword the 3416 note via the backlog CLI. 4. Re-run the gate over the last 400 commits and report counts.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-19 otgw-docs: after the push gate was fixed (task files with non-ASCII names were skipped because their quoted diff header was not read, TASK-3592), the 200-commit run lists 7 more real dash hits: the titles of task files 3578, 3579, 3580, 3581, 3582, 3583 and 3584 contain an em dash (they were created by the cloud lane port tasks). Add them to this task: reword the titles through the backlog CLI (title edit). Counts after the fix: dash 17, IPv4 1, path 1 over 200 commits.
<!-- SECTION:NOTES:END -->
