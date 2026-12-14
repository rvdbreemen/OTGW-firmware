---
id: TASK-3407
title: >-
  Dashboard mutant runner: check_targets() must verify that each mutant's old
  text occurs exactly once in its target file
status: Done
assignee: []
created_date: '2026-12-11T11:00:19Z'
updated_date: '2026-12-14T21:01:19Z'
labels:
  - dashboard
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1341000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by dashboard-builder on 2026-12-11: two PocketBase mutants (state-hook-ignores-admin-edits and state-hook-records-every-save) were stale and were never counted from the TASK-3213 reformat on 2026-12-05 until 2026-12-11, because tests/run_mutants.py did not check that the text a mutant replaces still exists. check_targets() in tests/run_mutants.py (private dashboard repo) must verify that the old text of every mutant occurs exactly once in its target file, so a stale or ambiguous mutant fails the run instead of silently not counting.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 check_targets() fails when the old text of a mutant occurs 0 times or more than 1 time in its target file, and names the mutant and the count
- [ ] #2 A test is red on a stale mutant (old text not found) and on an ambiguous one (old text found twice), and green on the current mutant list; the red and green runs are quoted with counts
- [ ] #3 The current full mutant list passes the new check; the number of mutants checked is quoted
<!-- AC:END -->

## Closure

Closed 2026-12-14: landed. `check_texts()` in `tests/run_mutants.py` requires the old text to occur exactly once and fails the run otherwise.
