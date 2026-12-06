---
id: TASK-2988
title: >-
  build.py: rename fails with WinError 183 on a rebuild of the same githash, and
  the consolidation step deletes every build/ subdirectory
status: Done
assignee:
  - '@claude'
created_date: '2026-11-21T01:53:00Z'
updated_date: '2026-12-06T23:30:24Z'
labels:
  - build
  - tooling
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1114000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-11-21 during the TASK-2949.5 heap A/B (two builds of 41827f966 that differ only in a -D flag). (1) rename_build_artifacts() (build.py ~1138-1157) uses Path.rename(); on Windows that raises FileExistsError [WinError 183] when build/OTGW-firmware-esp32-combo-<semver>.ino.bin already exists. It exists because create_build_directory() (build.py ~743-756) shutil.rmtree(build/) fails as soon as one file is locked (here build/logs/build-*.log, WinError 32) and only warns, so the previous build's artifacts stay. Result: exit 1 after a successful compile, no versioned artifacts. (2) The consolidation step after the build (build.py ~1113-1119, comment 'Remove empty subdirectories in build/') calls shutil.rmtree() on EVERY subdirectory of build/, not only empty ones: it deleted build/heapab-nodelay0/ with the saved artifacts of the first build (data loss). Evidence: scratchpad build2.log of otgw-dev 02:37-02:45, heapab-nodelay0 empty afterwards.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test reproduces (1): a build/ that already holds the versioned names makes rename_build_artifacts() raise on the old code and pass on the fix (the new artifact replaces the old one, or the old one is moved aside with a clear message)
- [x] #2 A host test reproduces (2): a non-empty subdirectory of build/ (e.g. build/keep/x.bin) is deleted by the old consolidation code and kept by the fix; empty subdirectories are still removed
- [x] #3 When the initial clean of build/ fails, the build reports which files were left and does not mix them with the new artifacts (no stale versioned file survives as if it were new)
- [x] #4 evaluate.py --quick no new FAIL; one esp32-combo build via build.bat shows the normal SUCCESS lines
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Fix in build.py: clean_build_directory() empties build/ file by file (create_build_directory reports what stayed; a left-over .bin/.elf/.zip stops the build with its name, a locked log does not); consolidate_build_artifacts() removes only subdirectories without files (nested empty ones too), non-empty ones are kept; rename_build_artifacts() uses _rename_artifact() = Path.replace(), so a rebuild of the same githash replaces the old versioned file instead of WinError 183. Lock semantics (machine-wide build lock) untouched.

Evidence: tests/test_build_artifact_housekeeping_2988.py, 8 tests on the real build.py functions (BUILD_DIR/TEMP_DIR patched to a temp dir, no build): RED on origin/dev build.py (3 failures + 1 error, incl. FileExistsError [WinError 183] and the deleted saved artifact), GREEN on the fix (8 OK). Neighbours green: test_build_lock 7, test_build_jobs 7, test_build_staging 18, test_build_log_tee 2, test_build_config_path 1, test_build_safeboot 11, test_build 16. evaluate.py --quick: 90 passed, 0 failed. NOT verified: the build.bat run of AC4 (coordinator order: no build now; wt-migrate build/ untouched); AC4 stays open until the next firmware build shows the SUCCESS lines.

Follow-up after the architect read: (a) consolidate is NOT a keep-store: create_build_directory() still empties ALL of build/ at the start of the next build (every githash); artifacts kept by 'non-empty subdirectory stays' survive only inside one build, the lasting copy is the archive (archive_build_artifacts). Bench consequence: copy artifacts to a stable place before flashing. (b) _rename_artifact catches OSError (a reader holding the target without FILE_SHARE_DELETE) and stops with a 'close whatever holds it' message, exit 1, no traceback. (c) clean_build_directory never follows a symlink or directory junction (st_file_attributes reparse-point check, works before Python 3.12): the link itself is removed, its target untouched. Evidence: tests/test_build_artifact_housekeeping_2988.py 11 tests; RED on da520c37c build.py (2 junction fails: a file OUTSIDE build/ was deleted through a real mklink /J junction, plus the rename traceback), GREEN now; test_build_lock, test_build_staging, test_build green; evaluate --quick 90/0.

2026-12-03 21:0x LANDED on origin/dev as 8e9d26b52 (da520c37c, a97cbb2d1). tests/test_build_artifact_housekeeping_2988.py 11 PASS; host gates 2026-12-03 evening: python evaluate.py --quick 0 failed. AC4 (one esp32-combo build via build.bat shows the SUCCESS lines) is open: it is verified on the next real build slot (the TASK-3230 build).

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC4 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Build half: ledger OTGW-field-data/_builds/2.0.0-beta.535.md:34 (written by build.py itself) reads verbatim "| 2026-12-04 06:53 | build.py | build | BUILD 2.0.0-beta.535+f64ff49 [esp32-combo]: .ino.bin 2284272 B sha256 d9517b1b3b68 (94.20 % of the app slot), .littlefs.bin 655360 B sha256 620e67abffd0, flash zip 6885051 B sha256 89702700c0de | D:\Users\Robert\Documents\GitHub\RvdB\wt-rel-535\build |". git merge-base --is-ancestor 8e9d26b52 f64ff49 returned ANCESTOR, so that build ran the fixed build.py. In origin/dev:build.py lines 3698-3711 the TASK-337 comment says every per-target failure calls sys.exit() earlier, then the "Build completed successfully!" banner prints and only after it append_build_ledger() runs (line 3711), so the ledger line proves the SUCCESS banner was printed for that esp32-combo build. Later build.py ledger lines (537, 538, 539, 543) show the same. Evaluator half: task notes line 43 on origin/dev, verbatim: "2026-12-03 21:0x LANDED on origin/dev as 8e9d26b52 (da520c37c, a97cbb2d1). tests/test_build_artifact_housekeeping_2988.py 11 PASS; host gates 2026-12-03 evening: python evaluate.py --quick 0 failed."
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: a50f1c5d6 and 8e9d26b52 on dev, earliest tag v2.0.0-beta.535; tests/test_build_artifact_housekeeping_2988.py exists; AC1-3 ticked red/green. I: AC4 (normal esp32-combo build) is satisfied by every beta build since. Commits: a50f1c5d6, 8e9d26b52. Earliest beta tag: v2.0.0-beta.535. Reason: Fix is merged and shipped in beta.535; the open AC4 is a routine build that has since happened repeatedly. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
