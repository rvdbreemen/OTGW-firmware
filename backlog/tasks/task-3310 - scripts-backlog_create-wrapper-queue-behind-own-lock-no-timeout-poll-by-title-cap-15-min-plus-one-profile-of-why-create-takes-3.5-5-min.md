---
id: TASK-3310
title: >-
  scripts/backlog_create wrapper: queue behind own lock, no timeout, poll by
  title, cap 15 min; plus one profile of why create takes 3.5-5 min
status: To Do
assignee: []
created_date: '2026-12-07T06:21:05Z'
updated_date: '2026-12-22T12:01:29Z'
labels:
  - process
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1281000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the daily retro 2026-12-07 finding 7 (OTGW-field-data/_retro/2026-12-07.md). backlog task create takes 3.5 to 5 minutes and holds one lock; three creates were killed as hung on 2026-12-06, one retry crashed after 280 s, and a follow-up task waited about four hours. 'Another task create/promote/demote operation is already in progress' appears in four sessions. Scope: a wrapper script and one measurement, no change to the backlog tool itself.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 scripts/backlog_create.py takes title, description and acceptance criteria, queues behind a lock file of its own, runs the real create in the background without a timeout, polls by title until the task id appears, prints the id, and gives up after 15 minutes with a clear message
- [ ] #2 Evidence quoted in the task notes: two simultaneous calls (the second waits, both get distinct ids) and a deliberately killed child (the wrapper reports it and the lock is cleared)
- [ ] #3 One profile of a create (node start, git scan of the task files, submodule handling) with the time per step, and what limits the number
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
