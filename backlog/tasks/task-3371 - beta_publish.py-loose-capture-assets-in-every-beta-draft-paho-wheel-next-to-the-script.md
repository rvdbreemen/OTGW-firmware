---
id: TASK-3371
title: >-
  beta_publish.py loose capture assets in every beta draft, paho wheel next to
  the script
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T12:19:18Z'
updated_date: '2026-12-10T16:22:02Z'
labels:
  - release
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1313000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Authority: Robert, second instruction relayed verbatim by OTGW Coordinator on 2026-12-10 at 12:44 (no message id): "Make sure to always include the capture script in every beta release asset, so people can easily use it." Today the capture tools ship only inside the flash zip (capture-mqtt-debug.bat, capture-mqtt-debug.sh, capture-mqtt-debug-macos.sh, otgw_capture.py, sat_log_to_csv.py, vendor/paho wheel, README); beta.584 has 5 assets and none of them is a loose capture file. A published beta is immutable, so beta.584 stays as it is; this applies from the next beta. Findings behind the file list: the launchers need otgw_capture.py next to them (scripts/capture-mqtt-debug.sh:21, .bat:41), the macOS wrapper only execs capture-mqtt-debug.sh, otgw_capture.py imports sat_log_to_csv from its own folder for the CSV conversion (scripts/otgw_capture.py:262) and loads paho from vendor/ next to it (scripts/otgw_capture.py:1590-1595), and without paho the MQTT stream is skipped while the other sources run (docstring lines 9-11). The zip members come from the Windows working tree, so .bat and .py carry CRLF there while the git blobs are LF (checked on d4c9b7a: equal after CRLF to LF). Measured 2026-12-10 13:08 (webui session, python -I -S so no site-packages, only 127.0.0.1): the loose set without the vendored wheel prints 'MQTT capture disabled: ModuleNotFoundError: No module named paho' and records no MQTT, while the full zip content prints 'MQTT capture started: paho-mqtt'. The launcher is named after the MQTT stream, so the loose set must work on its own (coordinator decision 2026-12-10 13:02): the wheel ships loose too (the zip member vendor/<name>, same sha256 compare, listed in SHA256SUMS) and load_paho() looks next to the script as well as in vendor/. scripts/otgw_capture.py ships in the flash zip, so its bytes change from the first beta after this lands.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Every beta draft gets the loose assets capture-mqtt-debug.bat, capture-mqtt-debug.sh, capture-mqtt-debug-macos.sh, otgw_capture.py, sat_log_to_csv.py and paho_mqtt-<ver>-py3-none-any.whl, each byte-identical to the flash zip member of the same name (the wheel is the member vendor/<name>; the upload is the zip member), and all are listed in SHA256SUMS next to the four existing assets
- [x] #2 The gate refuses before any draft exists when a loose capture file is missing from the flash zip or differs from the release commit (scripts/<name>, scripts/vendor/<name> for the wheel; text files compared after CRLF to LF because the zip is built from a Windows checkout, the wheel byte for byte); steps 7 and 9 refuse a draft or published release that lacks one or has another size or sha256
- [x] #3 The existing rule stays green: loose_asset_violations() finds no match for the new names (no loose .ino.bin or .littlefs.bin, TASK-3116), and the step 10 report prints the loose capture assets with their sha256
- [x] #4 scripts/otgw_capture.py load_paho() also finds the wheel next to the script (a flat folder with the loose files), as a separate small commit with its own test that is red on the old code (ModuleNotFoundError in a folder without vendor/) and green on the new one; vendor/ still wins when both exist
- [x] #5 Host tests for beta_publish.py are red on the old script (the draft has 4 assets and no capture file) and green on the new one: the extra assets and SHA256SUMS lines, a zip without a capture member, a zip member that differs from the release commit, a draft that lacks a loose asset; python scripts/run_tests.py and python evaluate.py --quick show no new failure
- [x] #6 The loose set is run in an empty folder (the six files only) under python -I -S: MQTT capture starts (paho found next to the script), the other sources run; the output is quoted in the notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-10 13:4x evidence (lane/ba-pagesdefault, commits eb4b7368e and 63aba1f71, not pushed yet). Empty-folder run, python -I -S, only 127.0.0.1, beta.584 zip content: loose set WITHOUT the wheel printed 'MQTT capture disabled: ModuleNotFoundError: No module named paho' (telnet, browser, crashlog, otframes, device-state, summary still ran); the zip layout printed 'MQTT capture started: paho-mqtt'. After eb4b7368e (load_paho also looks next to the script) the six loose files in an empty folder printed 'MQTT capture started: paho-mqtt, broker 127.0.0.1:1' and wrote mqtt.log, mqtt.stderr.log, telnet.log, otframes.log, summary.txt. tests/test_capture_paho_next_to_script.py: 1 of 5 red on the old load_paho (flat folder, ModuleNotFoundError), 5/5 green on the new one. tests/test_beta_publish_capture.py (12 tests) on the old beta_publish.py: 13 failures + 2 errors; on the new one: OK, 12 tests, 106 s. run_tests beta_publish release_assets_3116 release_manifest check_pages_release paho_next_to_script: 7 files passed, 0 failed (test_beta_publish 60 tests 491 s, capture 12 tests 180 s). otgw_capture.py ships in the flash zip, so the zip bytes change from the first beta after this lands (scripts/, not src/, no prerelease bump). The first task create failed with ENOENT: the long title made the file name exceed the Windows path limit (not a lock); short title since.

2026-12-10 13:5x, coordinator condition 3 (13:41): otgw_capture.py is in the flash zip (build.py puts scripts/otgw_capture.py, sat_log_to_csv.py and vendor/<wheel> into it), so the zip bytes change from the first beta after eb4b7368e lands, with NO firmware change: the .ino.bin and .littlefs.bin are untouched (src/ is not changed), the soak verdict is bound to the .ino.bin sha256 (beta_publish.py step 3), the zip githash rule (zip githash = release commit or an ancestor with no change under src/ or libraries) is unaffected, and no prerelease bump is involved (scripts/ is not a firmware path). What does change: the sha256 of the flash zip itself, which differs from the zip of the previous beta even for identical firmware. Consequence of step 3: a capture file changed in scripts/ AFTER the build is refused ('differs from scripts/<name> at the release commit'), because the zip would then carry a capture tool that is not the one in the tag; the fix is a rebuild, not a waiver.

Gate evidence 2026-12-10 14:51 on a3aebd625: python scripts/run_tests.py --no-host beta_publish release_assets_3116 release_manifest check_pages_release paho_next_to_script docs_no_em_dash release_stable_manifest = 10 files passed, 0 failed (test_beta_publish_pages_default 34 tests 438 s, test_beta_publish 60 tests, test_beta_publish_capture 12); python evaluate.py --quick = 104 passed, 0 failed, health 100.0 %.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed on origin/dev in the push 9422b1f93..92540c99d (2026-12-10 17:17, one push HEAD:dev, coordinator OK 17:17; git rev-parse --short HEAD = 92540c99d, git ls-remote origin refs/heads/dev = 92540c99d65625b81ab6c512999a3b5176a6f458, git cherry origin/dev HEAD = empty). Commits (ids after the rebase): 60561880e (otgw_capture.py finds the paho wheel next to itself, AC4) and 2dad2fe37 (every beta draft carries the capture tools as loose assets, equal to the flash zip; AC1 to AC3, AC5, AC6); the skill text is in 81a0cc5de.

Authority: Robert, second instruction relayed verbatim by OTGW Coordinator on 2026-12-10 at 12:44 (no message id): "Make sure to always include the capture script in every beta release asset, so people can easily use it."

Evidence (92540c99d): tests/test_beta_publish_capture.py 12 tests green (draft assets and SHA256SUMS lines, a zip without a capture member, a zip member that differs, the TASK-3116 loose-asset rule stays green); tests/test_capture_paho_next_to_script.py 5 tests green, red on the old code with ModuleNotFoundError in a flat folder; test_release_assets_3116 15 tests green (1 skipped, as before). AC6 (the six loose files run in an empty folder under python -I -S) is quoted in the notes. python scripts/run_tests.py --no-host beta_publish release_assets_3116 release_manifest check_pages_release paho_next_to_script docs_no_em_dash release_stable_manifest on 92540c99d (17:10-17:16) = 12 files passed, 0 failed, 0 timeout, 386.5 s pooled; python evaluate.py --quick = 104 passed, 0 warnings, 0 failed, health 100.0 %.

Not verified: a real GitHub draft with the six loose assets uploaded; every run used the fake gh. The first public beta draft shows it.
<!-- SECTION:FINAL_SUMMARY:END -->
