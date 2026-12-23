---
id: TASK-3587
title: >-
  settingsHelpGz.h on dev is stale after TASK-3581 edited settingsHelp.h;
  tests/test_progmem_assets_deflated.py is red
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T11:59:50Z'
updated_date: '2026-12-23T06:41:31Z'
labels:
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1480000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On origin/dev (4be94b44d) tests/test_progmem_assets_deflated.py fails 2 of 4 ('settingsHelpGz.h is stale'): settingsHelp.h grew to 20050 bytes of JSON (was 19893) but the committed header was not regenerated. Root cause: the unslotted 2.x ports of TASK-3581 and TASK-3566 landed without the language packs, the allow-list entry and the asset-header regeneration. Fix: regenerate with webui_pages.write_asset_headers and commit it with its own prerelease bump.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 settingsHelpGz.h regenerated, git diff empty after a second regeneration
- [x] #2 tests/test_progmem_assets_deflated.py: red on dev (2 failures), green on the fix; tests/test_webui_pages.py stays green
- [x] #3 The commit carries its own bin/bump-prerelease.sh bump and no gitlink change
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 otgw-webui, B2 evidence audit on the files of 7f052640f, logs and screenshots in OTGW-field-data/_comms/b2-bench/webui/: test_progmem_assets_deflated plus test_webui_pages red on 4be94b44d and on 2842f19f8~1 (2 failures, 19 pass), green 21/21 on a8840fd42~1 and 7f052640f; a second regeneration leaves settingsHelpGz.h unchanged. Correction: 98beee3a7 holds only this task file. The stale header was first regenerated in 2842f19f8 (TASK-3629, with its own version bump); a8840fd42 regenerated it again after its own settingsHelp.h change. AC3 left open for that reason.

2026-12-22 otgw-webui: AC3 is met by 2842f19f8 (TASK-3629), the commit that first delivered the regenerated header: it carries its own bump (beta.694 to beta.695), has no gitlink change and is in 35c76280a. 98beee3a7 had no code; a8840fd42 regenerated the header again with its own bump (719 to 720).

2026-12-23 otgw-docs, done sweep on Robert's order (typed 06:50, relayed by the coordinator). Tests named "rerun" ran this morning on 3b2ecd4ce, one file at a time.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: settingsHelpGz.h regenerated; a second regeneration leaves it unchanged (note of 2026-12-22).
AC2: test_progmem_assets_deflated plus test_webui_pages red on the old code (2 failures), green today (4 OK and 17 OK).
AC3: the commit that delivered the regenerated header is 2842f19f8 (TASK-3629): own prerelease bump, no gitlink change, in beta.750.
Not verified: no unit check of the served asset for this task.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
