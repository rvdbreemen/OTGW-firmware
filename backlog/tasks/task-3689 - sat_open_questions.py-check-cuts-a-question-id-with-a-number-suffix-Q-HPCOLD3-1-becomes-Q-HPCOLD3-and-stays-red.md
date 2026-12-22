---
id: TASK-3689
title: >-
  sat_open_questions.py --check cuts a question id with a number suffix
  (Q-HPCOLD3-1 becomes Q-HPCOLD3) and stays red
status: To Do
assignee: []
created_date: '2026-12-22T02:00:10Z'
labels:
  - tooling
  - sat
dependencies: []
priority: low
ordinal: 3674000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The register check reports a missing queue row that exists. Reproduction on origin/dev 51b800ee5 with the register at 00d1849: python scripts/sat_open_questions.py --check prints 'ledger: Q-HPCOLD3 is named in the heading of register entry 687 but the queue table has no row for it' and exits 1. The table has the rows Q-HPCOLD3-1 and Q-HPCOLD3-2. Cause, from reading the code: the pattern QID (a word boundary, Q-, capitals and digits, one optional lower case letter) has no part for a number suffix, while ROW accepts it. The check is therefore red on a correct register, so a real missing row can go unnoticed. Related but separate: TASK-3503 (status word decided).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A test with a heading that names Q-HPCOLD3-1 and a table row Q-HPCOLD3-1 fails on the old code and passes on the fix
- [ ] #2 A heading that names an id with a suffix and has no row of its own is still reported, also when a row with the base id or another suffix exists
- [ ] #3 Ids without a suffix (Q-MINSP2a, Q-3304a) are read as before, and python scripts/sat_open_questions.py --check exits 0 on the current register
<!-- AC:END -->
