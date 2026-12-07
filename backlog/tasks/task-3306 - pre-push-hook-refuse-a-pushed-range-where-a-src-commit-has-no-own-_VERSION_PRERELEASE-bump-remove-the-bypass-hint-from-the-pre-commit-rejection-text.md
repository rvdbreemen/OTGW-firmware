---
id: TASK-3306
title: >-
  pre-push hook: refuse a pushed range where a src commit has no own
  _VERSION_PRERELEASE bump; remove the bypass hint from the pre-commit rejection
  text
status: To Do
assignee: []
created_date: '2026-12-07T06:13:49Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1277000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the daily retro 2026-12-07 finding 1 (OTGW-field-data/_retro/2026-12-07.md). Five src commits reached origin/dev without their own _VERSION_PRERELEASE bump: e08985e2a, 576b9846f, 598274e45, a75b33106, 90b748952. .githooks/pre-push has no bump check; the check lives only in .githooks/pre-commit, and a rebase runs no commit hooks, so a restack that drops bumps reaches dev unnoticed. The pre-commit rejection text also advertises the bypass OTGW_BUMP_HOOK_DISABLE=1. Robert chose 'per commit, pre-push check' on 2026-12-07 (interactive). Scope: hook scripts only, no firmware change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 pre-push checks every commit in the pushed range that touches src/OTGW-firmware or src/libraries (not only version.h and version.hash) for its own +#define _VERSION_PRERELEASE line and refuses the push with the commit list when one is missing
- [ ] #2 Red on the five commits e08985e2a 576b9846f 598274e45 a75b33106 90b748952, green on the seven src commits of the same window that carry a bump, and red on a copy of the old pre-push (evidence quoted in the task notes)
- [ ] #3 The pre-commit rejection text no longer names the bypass variable; the variable keeps working for the maintainer
- [ ] #4 A docs-only push and a push of a commit without src changes pass unchanged
<!-- AC:END -->
