---
id: TASK-3497
title: >-
  Run scripts/check_done_gate.py on a staged Done status (commit-msg or
  pre-commit); the exempt form for housekeeping closes is a policy choice for
  Robert
status: To Do
assignee:
  - '@poc-dev'
created_date: '2026-12-17T05:59:51Z'
labels:
  - process
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1404000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: retro OTGW-field-data/_retro/2026-12-17.md finding 5. The waiver form drifted because the form is checked only when someone runs the scan. Evidence in the retro: 1c848113e (21:17, TASK-3173 waiver lines in the done-gate format, one per AC), 6f811d769 (21:11, 3173 closed Done first, so Done preceded the form fix), 45f79afd1 (02:42, form-correct lines for 3416, 1740, 3210, 3299, 3299.1, with done-gate scan counts), coordinator transcript 21e6e107 line 116740 on the 14 housekeeping closes; scripts/check_done_gate.py exists on origin/dev. Cost: about four commits and a coordinator proposal for what should have been one; risk: a task Done on the board without evidence. Proposal: commit-msg or pre-commit runs check_done_gate.py on staged backlog/tasks/*.md whose status becomes Done and refuses a waiver line that is not in the form. POLICY CHOICE, not decided here: an explicit 'Superseded:' exempt form for housekeeping closes. With it, closing superseded tasks is faster but an unticked AC can hide; without it, every close needs a waiver line per open AC. The coordinator puts this to Robert as one question (his delegation of 2026-12-16 22:33 applies only if the coordinator applies it; I do not decide it); the hook part does not wait for it. Retro estimate: 1 to 2 hours. Owner: poc-dev. No src change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Hook: a staged task file whose status changes to Done and that holds an open AC with an old-form waiver line is refused with the line quoted; red on the old hook, green with a form-correct line
- [ ] #2 A staged Done status with every AC ticked passes; a staged edit that does not change the status to Done does not run the check; the runs are shown
- [ ] #3 The exempt 'Superseded:' form is implemented only after Robert's own sentence on it is quoted in the task notes (DM id or interactive HH:MM); until then the hook has no exempt form and the notes say so
- [ ] #4 python scripts/run_tests.py shows no new failure; the Final Summary names what was not verified
<!-- AC:END -->
