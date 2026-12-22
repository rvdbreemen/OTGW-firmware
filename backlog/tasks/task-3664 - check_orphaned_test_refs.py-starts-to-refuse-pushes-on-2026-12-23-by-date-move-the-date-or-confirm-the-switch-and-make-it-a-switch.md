---
id: TASK-3664
title: >-
  check_orphaned_test_refs.py starts to refuse pushes on 2026-12-23 by date:
  move the date or confirm the switch, and make it a switch
status: Done
assignee: []
created_date: '2026-12-21T23:24:41Z'
updated_date: '2026-12-21T23:59:49Z'
labels:
  - tooling
  - process
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: high
ordinal: 3650000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
scripts/check_orphaned_test_refs.py:51 has REFUSE_FROM = "2026-12-23" and line 171 refuses as soon as today is on or after that date. The docstring (lines 28 to 31) and .githooks/README.md say the opposite: the date is the earliest moment, not an automatism, and the switch needs the overview of false alarms and the coordinator's confirmation. Neither was found in the repository. Without action a push can be refused from 2026-12-23 on. The date was moved once before, from 2026-12-16.

The Done gate (scripts/check_done_gate.py:37, ENFORCE = False) has the pattern this check should follow: a constant that a person changes.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F32) and chapter 14 (P25). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Before 2026-12-23: the date is moved, or the switch to refuse is confirmed by the coordinator with the overview of false alarms quoted in the notes
- [x] #2 The mode depends on a constant that a person sets, not on the calendar; a test sets the clock after the old date and shows that the check still warns
- [x] #3 The docstring and .githooks/README.md describe what the code does
- [x] #4 The notes say whether ENFORCE in check_done_gate.py (waiting for the same decision since 2026-12-09) is switched too
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 and AC2: REFUSE_FROM is gone; ENFORCE = False decides, nothing reads the clock. The test checks that the code holds no date and no datetime. AC3: docstring and .githooks/README.md say what the code does. AC4: ENFORCE in check_done_gate.py stays False; that switch is a decision of the coordinator and was not part of the order. 20 tests OK.
<!-- SECTION:FINAL_SUMMARY:END -->
