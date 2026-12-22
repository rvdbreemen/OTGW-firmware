---
id: TASK-3675
title: >-
  Issue sweep: the last-checked stamps leave git and are written after the
  triage
status: Done
assignee: []
created_date: '2026-12-21T23:25:18Z'
updated_date: '2026-12-22T00:01:07Z'
labels:
  - process
  - cleanup
  - agentic
milestone: 2.0.0
dependencies: []
references:
  - docs/process/agentic-setup-reference-2026-12-21.md
priority: medium
ordinal: 3661000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The three files .claude/discord_last_checked.txt, .claude/github_last_checked.txt and .claude/tweakers_last_checked.txt are tracked and ignored at the same time. Decision D5 of docs/plans/2026-11-20-repo-cleanup-plan.md is A: git rm --cached, each tree keeps its own state; it was not carried out. /check_otgw_issues writes the stamp in Phase 1 step 4, for a source that was read in full, but before the triage of Phase 2 and the hand-off of Phase 3. When a run stops in between, the next run skips the items that were read and never filed. /backlog_discord has the same order (Phase 1 step 6); its Phase 0 covers part of the risk.

Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13 (F15) and chapter 14 (P8). Filed on Robert's order in the Cowork session, 2026-12-22: "Kan je all bevindingen opnemen in de backlog, met voldoende detail."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 git ls-files .claude shows none of the three stamp files; the ignore line stays and the local files are kept
- [x] #2 /check_otgw_issues and /backlog_discord write the stamp after the hand-off, with the time at which the reading started, so that items that arrived during the run are read next time
- [x] #3 A run without a stamp file has a stated default and does not fail
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: git ls-files .claude shows none of the three; the ignore lines were there already. A worktree that pulls this commit loses its local copy once. AC2: both commands note the start time and write the stamp as their last step. AC3: a missing stamp counts as 3 days ago (/check_otgw_issues) and as 1 hour ago (/backlog_discord, as before; its Phase 0 reads the unanswered messages anyway).
<!-- SECTION:FINAL_SUMMARY:END -->
