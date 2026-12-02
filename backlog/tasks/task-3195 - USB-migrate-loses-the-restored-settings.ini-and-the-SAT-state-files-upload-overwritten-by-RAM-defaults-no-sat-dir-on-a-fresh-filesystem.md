---
id: TASK-3195
title: >-
  USB --migrate loses the restored settings.ini and the SAT state files (upload
  overwritten by RAM defaults; no /sat dir on a fresh filesystem)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-02T12:26:00Z'
updated_date: '2026-12-02T12:35:00Z'
labels:
  - process
  - bug
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1221000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Bench .63, beta.516, 2026-12-02 13:12: flash_otgw --migrate uploads settings.ini after the unit is back, then /ReBoot. The unit came up on defaults (29 keys differ). Cause 1 (code): handleFileUpload replaces the file but not the RAM settings; doRestart()/flush/direct writeSettings() then write RAM over the uploaded file. Cause 2: /sat/sat_preset.json and /sat/sat_hcr.json uploads fail because handleFileUpload does not create /sat. Evidence: OTGW-field-data/bench-63/2026-12-02_flip516_after/. Fix: guard writeSettings() until next boot after a settings.ini upload; create parent dirs on upload.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test compiles the real guard and shows writeSettings blocked after an upload, red on beta.516 code, green on the fix
- [x] #2 A host test compiles the real mkdir helper: /sat/x.json creates /sat, red then green
- [x] #3 evaluate.py --quick no new FAIL; esp32-combo build
- [ ] #4 Bench: USB --migrate on .63 with the final build keeps settings.ini and both SAT files (compare_settings clean)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-02 13:3x: tests/test_migrate_settings_upload_guard.py red on the HEAD copies of FSexplorer.ino and settingStuff.ino (block fs-upload-mkdir not found, 0 tests run), green on the fix (8 tests OK: /sat/x.json creates /sat, nested /a/b/c.json creates /a then /a/b, root and existing dir make nothing; after settingsNoteFileReplaced() two writeSettings() are skipped and dirty/side effects cleared; wiring: writeSettings starts with the guard, readSettings clears it, upload handler notes /settings.ini only after mkdir+open). 40 other host tests that read FSexplorer.ino/settingStuff.ino: 0 fail. evaluate.py --quick: 108 checks, 0 failed. Full webui suite on the flip lane tree: 123 files pass, 0 fail.
<!-- SECTION:NOTES:END -->
