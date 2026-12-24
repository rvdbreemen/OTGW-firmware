---
id: TASK-3448
title: >-
  test_release_assets_3116.py is red on the origin/dev tip: the old 1.x
  flash_otgw.sh exits 1, not the documented 2
status: To Do
assignee: []
created_date: '2026-12-14T23:58:22Z'
updated_date: '2026-12-23T23:26:15Z'
field_updated_at:
  content: '2026-12-23T23:26:15.391Z'
labels:
  - tests
milestone: 2.1.0
dependencies: []
references:
  - tests/test_release_assets_3116.py
  - >-
    backlog/tasks/task-3116 -
    2.x-releases-publish-no-loose-asset-a-1.x-flash-tool-matches-so-an-old-1.x-tool-stops-instead-of-erasing-an-ESP8266-when-2.x-is-GitHub-Latest.md
priority: medium
ordinal: 1375000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by the TASK-3382 sweep on origin/dev 67b73573a (worktree wt-3382-sweep, -j 1). tests/test_release_assets_3116.py OldTools.test_empty_dir_1x_sh_never_reaches_the_download_branch asserts rc == 2 for flash_otgw.sh at tag v1.7.10 run in an empty directory; on this machine it returns 1 ('AssertionError: 1 != 2'), so the test file fails 1 of 20 (1 skipped). The test's own docstring says the script exits 2 right after 'esptool: ...' because find_highest_version() fails under set -e + pipefail; exit 1 means a different failure point. Could be shell-version dependent (Git Bash 5.x here vs the CI bash) or a real change in the script's exit path; that has to be decided before the assertion is changed. Unrelated to the TASK-3440/3309 work in the lane.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Decide with evidence whether the exit code differs because of the host shell (run the tag's script under the same bash the CI uses) or because the script changed; quote the failing command and both exit codes.
- [ ] #2 If the test's FACT is shell-dependent, make the test accept both exit paths with a comment; if the script changed, fix the assertion to the real behaviour and keep the guard that the download branch is unreachable.
- [ ] #3 The file is green in the full sweep and its own run, on this machine and (when available) in CI.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Milestone 2.0.0 to 2.1.0. Robert, interactive, read back 00:08 on 2026-12-24 by the coordinator: "Ja, alle negen (Recommended)", for TASK-3126, 3142 and 3385 to 2.0.1 and TASK-3448, 3462, 3500, 3616, 3645 and 3646 to 2.1.0. Status and criteria unchanged.
<!-- SECTION:NOTES:END -->
