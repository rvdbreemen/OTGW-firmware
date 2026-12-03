---
id: TASK-3245
title: >-
  docs/guides/backlog-cli.md: add an 'if the CLI hangs' section
  (remote_operations and check_active_branches, 100 s versus 13 s) and the
  installed-version note
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-12-03 23:35'
updated_date: '2026-12-03 23:35'
labels:
  - docs
dependencies: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The backlog CLI hung for 100 s in a worktree with many active branches: backlog/config.yml has remote_operations true and check_active_branches true, so each call scans remotes and all active lanes (user CPU 0.1 s). With both set to false in the worktree, unstaged, the same task create took 13 s. check_active_branches also keeps task ids from colliding across lanes, so the shared config stays unchanged. The guide also documents options (-m, --modified-file, comments) that the installed CLI 1.40.0 does not have.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 docs/guides/backlog-cli.md has a section 'If the CLI hangs' with the cause, the 100 s versus 13 s measurement, the unstaged per-worktree override restored afterwards, never committed, one CLI call at a time and node cli.js directly
- [x] #2 The guide says which options need a newer CLI than the installed 1.40.0 (milestone -m on create and edit)
- [x] #3 tests/test_docs_no_em_dash.py passes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone: 2.0.0 (not set in the front matter, CLI 1.40.0 has no milestone option; see the guide section).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Added the section 'If the CLI hangs' to docs/guides/backlog-cli.md: cause (remote_operations and check_active_branches in backlog/config.yml), the 100 s versus 13 s measurement, the unstaged per-worktree override that is restored with git checkout, one CLI call at a time and node cli.js directly, plus the installed-version note (1.40.0 has no -m or --milestone). Evidence: python -m pytest -q --capture=sys tests/test_docs_no_em_dash.py: 2 passed. The 100 s and 13 s timings are one run each (n=1) on a machine at about 100 percent CPU; not verified on an idle machine.
<!-- SECTION:FINAL_SUMMARY:END -->
