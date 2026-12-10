---
id: TASK-3382
title: >-
  SAT: full SAT test sweep (-j 1) and evaluate --quick on the current dev tip,
  with the ADR-199 note from TASK-3167 AC4
status: To Do
assignee: []
created_date: '2026-12-10T20:01:46Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
ordinal: 1316000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3167 (forced Done by the 2026-12-10 backlog audit). TASK-3167 AC4 asked for 'python evaluate.py --quick shows no new FAIL; full SAT sweep -j 1 green on the tip; ADR-199 amendment written as a PROPOSED ADR via adr-kit if the decision rule changes'. No full sweep on a tip is evidenced in that task. Status check only: no SAT behaviour change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The full tests folder sweep with -j 1 is green on a named tip commit of origin/dev (counts quoted: files, passed, failed, skipped)
- [ ] #2 python evaluate.py --quick shows no new FAIL on that tip
- [ ] #3 The result is written to this task, including the ADR-199 note from TASK-3167 AC4 (amendment as a Proposed ADR via adr-kit only if the decision rule changed, otherwise a line saying it did not)
<!-- AC:END -->
