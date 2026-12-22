---
id: TASK-3503
title: >-
  sat_open_questions.py learns the status word decided for the 24 hour rule
  (register entries 678 and 679, SD-AUTO ids)
status: To Do
assignee: []
created_date: '2026-12-17T08:59:15Z'
updated_date: '2026-12-22T12:05:56Z'
labels:
  - process
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1408000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The 24 hour rule (Robert, 2026-12-17, register entries 678 and 679) adds a fifth status for a question in docs/sat/decisions/open-questions.md: decided (decided without Sergeant D's answer, with the SD-AUTO-YYYYMMDD-NN id and the register entry). scripts/sat_open_questions.py and tests/test_open_questions_status.py know only queued, asked, answered and dropped. Until this task lands, such a row is written as 'dropped: decided without his answer, SD-AUTO-...'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 scripts/sat_open_questions.py treats a status that starts with 'decided' as closed (not in the Live queue) and requires an SD-AUTO id and a register entry number in the row
- [ ] #2 tests/test_open_questions_status.py has a failing-then-passing case: a 'decided' row without an SD-AUTO id fails, with the id and an entry number passes; python tests/test_open_questions_status.py exits 0
- [ ] #3 docs/sat/decisions/open-questions.md status-values text names decided (register side commit first, then the pointer)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
