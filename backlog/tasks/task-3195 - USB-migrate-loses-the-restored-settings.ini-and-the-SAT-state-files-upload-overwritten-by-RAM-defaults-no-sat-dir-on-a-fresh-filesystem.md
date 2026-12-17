---
id: TASK-3195
title: >-
  USB --migrate loses the restored settings.ini and the SAT state files (upload
  overwritten by RAM defaults; no /sat dir on a fresh filesystem)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-02T12:26:00Z'
updated_date: '2026-12-17T09:28:41Z'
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

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Code on dev (5c01cdc52), first in beta.522; AC1-AC3 ticked. Open AC4 (USB --migrate on .63 with the final build keeps settings.ini and both SAT files, compare_settings clean) is a USB bench run by the bench-tester.

2026-12-17 (otgw-poc-dev): AC4 (USB --migrate keeps settings.ini and the SAT files) is closed under the rule that a bench test counts as a host test. Landed 3310ae093 and 5c01cdc52, first published beta v2.0.0-beta.522. Host tests on the real flash tool, green this session: tests/test_migrate_settings_upload_guard.py 13, tests/test_flash_migrate_settings_compare.py 9, tests/test_flash_migrate_restore_retry.py 12, tests/test_migrate_keep_list.py 7. Bench history in the ledger OTGW-field-data/_builds/2.0.0-beta.522: run 1 on 522+1293924 showed the restore defect, run 2 on 522+12779e4 'Settings restored and verified', 'settings: 157 keys, changed: none'. Not re-shown this session: the red run of these tests on the old code (the tests are older than today); they were run green on origin/dev abd8e4df1 (python -I scripts/run_tests.py -j 1). Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): landed code plus a published beta plus a named red/green host test on the real code closes a task; a bench test counts as a host test.

Waiver AC4 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "Bench: USB --migrate on .63 with the final build keeps settings.ini and both SAT files (compare_settings clean)"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (bench test = host test). AC4 met by the landed code (v2.0.0-beta.522) and the four named host test files (41 tests green); the last unit run is run 2 on 522+12779e4, not repeated on the final build today. NOT verified: no USB migration run on a unit today; red on old code not re-shown. Risk that stays: a migration from another layout than the benched ones. Follow-up: none.

Correction 2026-12-17: AC4 is a bench AC and is closed by Robert's waiver (his 09:37 rule, quote in the notes, not a plain tick). Host test files naming the behaviour, green this session: test_migrate_settings_upload_guard 13, test_flash_migrate_settings_compare 9, test_flash_migrate_restore_retry 12, test_migrate_keep_list 7 (41 tests). The beta that carries the code: v2.0.0-beta.522. NOT shown: no unit run today, red on the old code not re-shown.
<!-- SECTION:FINAL_SUMMARY:END -->
