---
id: TASK-3896
title: 'Build ledger: the check for the same binary misses files that change the image'
status: Done
assignee:
  - '@otgw-docs'
created_date: '2026-12-26T11:50:42Z'
updated_date: '2026-12-26T11:51:34Z'
field_updated_at:
  status: '2026-12-26T11:51:34.326Z'
  content: '2026-12-26T11:51:31.597Z'
labels:
  - tooling
  - release
milestone: 2.0.0
dependencies: []
references:
  - scripts/buildledger.py
  - tests/test_buildledger_image_inputs.py
priority: high
ordinal: 3852000
workflow_history:
  - at: '2026-12-26T11:50:46Z'
    status: To Do
  - at: '2026-12-26T11:50:51Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T11:51:31Z'
    checked: {ac: [1, 2, 3, 4, 5]}
  - at: '2026-12-26T11:51:34Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The publish check may accept the soak of another commit when nothing changed that can change the image (TASK-3358). It compares the files in SAME_BINARY_PATHS of scripts/buildledger.py. That list was written by hand and is not complete. For example, a change in the patches of ESPAsyncWebServer changes the firmware, and the check still says: the same binary. A changed build could then be published on the soak of another one.

Reported by otgw-heap. Robert, typed in the coordinator session, 2026-12-26 12:40: "Fix build ledger voor RC3."

What has to change: the list holds every file of the repository that can change the app, the LittleFS image, the safeboot image or the partition table, and a test derives those files from the build itself, so that a new build script or patch cannot be forgotten.

This is a tool. The firmware does not change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 SAME_BINARY_PATHS holds every file of the repository that a build reads and that can change an image, with the reason per file next to the list
- [x] #2 A test derives those files from platformio.ini, build.bat, build.sh, build.py and the scripts they use. It is red on the old list and green on the new one, and red again when any entry it derives is taken out
- [x] #3 Two commits that differ only in one of the added files are refused as the same binary. With the old list they were accepted
- [x] #4 The pairs of commits in the existing ledgers are compared again with the new list, and the result is in the notes
- [x] #5 tests/test_buildledger.py passes and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-26 12:43 to 12:51 otgw-docs, evidence (files in OTGW-field-data/_evidence/task-3896/):
#1: 11 entries added, the reason per entry is in the comment above the list in scripts/buildledger.py: the two ESPAsyncWebServer patch scripts, scripts/patches/, the linker script hook and its helper, include/ (sdkconfig.h), the replay log that is compiled in, config.py, requirements-build.txt, build.bat and build.sh.
#2: tests/test_buildledger_image_inputs.py, 5 tests. Old list: 1 failure that names the missing files (red_old_list.txt). New list: OK (green.txt). Every entry taken out once: red for all, except data/ (each_entry_removed.txt). data/ is in the list because Robert named it; the real folder is under src/, which is in the list.
#3: 11 pairs in a scratch repository, one per added entry: the old list says the same binary, the new list refuses (old_and_new_rule.txt).
#4: four pairs stand in the ledgers. With the new list the difference is empty for all four, as before (old_and_new_rule.txt). No earlier decision changes.
#5: tests/test_buildledger.py: 61 tests, OK. evaluate.py --quick: 123 checks, 113 passed, 0 failed (evaluate.txt).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The list SAME_BINARY_PATHS in scripts/buildledger.py now holds every file of the repository that a build reads and that can change an image. Eleven entries were missing. A new test derives the inputs from the build and is red when one is missing.
#1: 11 entries added, reason per entry in the comment above the list.
#2: tests/test_buildledger_image_inputs.py is red on the old list, green on the new one, and red when any derived entry is taken out.
#3: pairs that differ in one added file: accepted with the old list, refused with the new one, for all 11.
#4: the four pairs in the ledgers keep the same outcome, so no published build was accepted wrongly through one of these pairs.
#5: test_buildledger.py 61 tests OK; evaluate.py --quick 0 failed.
Limits: no real build was made to compare images. The test does not see a file name that is put together at run time, or a change outside the repository; the platform and the libraries are pinned in platformio.ini. scripts/beta_publish.py has its own list for the release commit; that check was not changed here.
<!-- SECTION:FINAL_SUMMARY:END -->
