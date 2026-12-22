---
id: TASK-3587
title: >-
  settingsHelpGz.h on dev is stale after TASK-3581 edited settingsHelp.h;
  tests/test_progmem_assets_deflated.py is red
status: To Do
assignee: []
created_date: '2026-12-19T11:59:50Z'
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
- [ ] #1 settingsHelpGz.h regenerated, git diff empty after a second regeneration
- [ ] #2 tests/test_progmem_assets_deflated.py: red on dev (2 failures), green on the fix; tests/test_webui_pages.py stays green
- [ ] #3 The commit carries its own bin/bump-prerelease.sh bump and no gitlink change
<!-- AC:END -->
