---
id: TASK-3244
title: >-
  tests/test_manual_generated.py red on dev: docs/MANUAL.md was hand-edited,
  regenerate it
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-12-03 23:31'
updated_date: '2026-12-03 23:35'
labels:
  - docs
dependencies: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
test_manual_generated failed 3 of 4 on origin/dev 65ab550e1: commit 26105ad19 edited docs/MANUAL.md by hand with the chapter-relative link ../../guides/remote-telemetry.md; scripts/build_manual.py writes guides/remote-telemetry.md. Fixed by regenerating in 98f83c46c. Found by otgw-poc-dev, relayed by the coordinator.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 tests/test_manual_generated.py red on origin/dev 65ab550e1 (3 failed, 1 passed) and green after the regeneration in 98f83c46c (6 passed with tests/test_docs_no_em_dash.py)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Cause: commit 26105ad19 hand-edited the generated docs/MANUAL.md with the chapter-relative link ../../guides/remote-telemetry.md. scripts/build_manual.py writes that link as guides/remote-telemetry.md, so test_manual_generated.py failed 3 of 4 (test_check_flag_exit_code, test_matches_generated, test_relative_links_resolve).

Lesson: generated docs are regenerated with python scripts/build_manual.py, never hand-edited. Edit the chapter under docs/manuals/en or nl, run the generator, then run tests/test_manual_generated.py.

Backlog CLI note: in a worktree with many active branches the CLI hangs at 100 s because backlog/config.yml has remote_operations true and check_active_branches true. For a one-off task create, set both to false locally (never stage that change), run the command (13 s), and restore the file. The TASK-3042 guard still catches a duplicate id at commit.

Milestone: 2.0.0 (not set in the front matter: the installed backlog CLI is 1.40.0 and has no --milestone or -m option on task create or task edit; docs/guides/backlog-cli.md documents -m from a newer version).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Fixed in 98f83c46c (docs: regenerate docs/MANUAL.md with scripts/build_manual.py). Evidence: python -m pytest -q --capture=sys tests/test_manual_generated.py on a clean worktree of origin/dev 65ab550e1: 3 failed, 1 passed. After regeneration: python -m pytest -q --capture=sys tests/test_manual_generated.py tests/test_docs_no_em_dash.py: 6 passed. Not verified: the whole docs test set.
<!-- SECTION:FINAL_SUMMARY:END -->
