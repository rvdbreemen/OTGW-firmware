---
id: TASK-3198
title: An upload named /settings.upl is committed as settings.ini
status: To Do
assignee: []
created_date: '2026-12-02T13:26:00Z'
labels:
  - process
  - bug
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1224000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3195 (architect nit). handleFileUpload sends only /settings.ini to /settings.upl and commits it at the end; but an upload whose target name IS /settings.upl is also treated as the settings upload (the end test compares the open temp file's path), so it replaces settings.ini. Fix: carry an explicit per-request flag (set at index 0 when fsIsSettingsPath matched) instead of comparing the temp name; or refuse uploads to /settings.upl. Test: upload to /settings.upl leaves settings.ini untouched.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host or wiring test: an upload named settings.upl does not touch settings.ini, red on 3310ae093, green on the fix
- [ ] #2 evaluate.py --quick no new FAIL
<!-- AC:END -->
