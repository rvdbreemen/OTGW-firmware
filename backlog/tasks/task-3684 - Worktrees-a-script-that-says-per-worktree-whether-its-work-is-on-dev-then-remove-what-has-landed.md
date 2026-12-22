---
id: TASK-3684
title: >-
  Worktrees: a script that says per worktree whether its work is on dev, then
  remove what has landed
status: Done
assignee: []
created_date: '2026-12-21T23:25:57Z'
updated_date: '2026-12-22T00:21:26Z'
labels:
  - tooling
  - cleanup
  - agentic
milestone: 2.1.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: low
ordinal: 3671000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On the workstation 77 worktrees stood on 2026-12-22, of which 18 without a branch (counted on 2026-12-21, then 76). The lane rule is to remove the branch and the worktree right after landing. An unfinished lane cannot be told from a forgotten one. TASK-3464 AC3 asks for a list of worktrees and branches, but nothing carries it out. The worktree of this review, wt-docs-agentic, is one of the 77 and is removed when its branch has landed.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F36) and chapter 14 (P31). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A script prints per worktree: path, branch, last commit date, dirty or clean, commits not on origin/dev (git cherry), and one verdict: landed, open work, or unclear
- [x] #2 The script removes nothing; a test covers a landed lane, a lane landed by rebase, a dirty tree and a detached head
- [x] #3 Worktrees with the verdict landed and a clean tree are removed with git worktree remove after the owner or the coordinator agrees; everything else stays
- [x] #4 Leftover directories go to RvdB/OTGW-worktree-leftovers/; the count before and after is in the notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC1 and AC2: scripts/worktree_report.py removes nothing; tests/test_worktree_report.py covers landed, landed by rebase, ahead, dirty, untracked, detached and a missing folder.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 and AC2: scripts/worktree_report.py removes nothing; tests/test_worktree_report.py covers landed, landed by rebase, ahead, dirty, untracked, detached and a missing folder. First run on 2026-12-22: 77 worktrees, 14 landed, 62 open work, 1 main. AC3: on Robert's order five landed worktrees with nothing outside git in them are gone (wt-task-lastseen, wt-sat680, wt-pilot-lastseen, wt-task3588, wt-newtask2) with their two lane branches. Left for their owners: wt-docs-b706, wt-rmt-base and wt-rmt-int (used the day before), and wt-rel642, wt-bisect-dev, wt-i18n-it, wt-alpha671, wt-docs-tests and wt-3483 (landed, but with build output or a keep folder that git does not hold). AC4: 77 before, 72 after. The 62 with open work, among them eight dead-code lanes of 2026-12-13, are for the coordinator: python scripts/worktree_report.py prints the list.
<!-- SECTION:FINAL_SUMMARY:END -->
