---
id: TASK-3394
title: >-
  Flash tools default to keeping the settings: factory reset only as an
  explicit, confirmed choice (flash_otgw.bat, flash_otgw.sh, flash_esp.py)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-10T22:11:26Z'
updated_date: '2026-12-31T21:33:00Z'
labels:
  - tooling
  - flash
milestone: 2.0.4
dependencies: []
priority: medium
ordinal: 1326000
field_updated_at:
  status: '2026-12-31T00:22:46.891Z'
  assignee: '2026-12-31T00:22:46.891Z'
  content: '2026-12-31T21:14:59.951Z'
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 23:06 (relayed by the coordinator): 'Standaard behoudend: instellingen bewaren'. Follow-up of TASK-3374 (menu option 1 label told the truth about settings but the default still resets them when the filesystem image is written). The menu default of the flash tools keeps the settings; a factory reset is only an explicit choice with a confirmation. Owner: none yet. Plan names the files and the test.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The default menu choice of flash_otgw.bat and flash_otgw.sh and the default path of flash_esp.py keep the settings (WiFi login and settings.ini) when the unit is flashed; evidence: the menu printed by both scripts and the command line each default produces (no flash against a unit)
- [x] #2 A factory reset (filesystem erase) is reachable only through an explicit menu choice or flag and asks for a confirmation that names what is lost; evidence: the same printouts
- [x] #3 A test or grep gate fails when the default path erases the settings and when the README.txt generator in build.py, README_NL.txt, README.md and docs/MANUAL.md disagree with the menu, red on the old text, green on the fix (the TASK-3374 gate is the starting point)
- [ ] #4 Evidence of the real default path on one bench unit is requested from the bench-tester through the coordinator; the developer never flashes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Plan 2026-12-10 (otgw-docs; files opened at origin/dev ef2a6edd0, nothing edited yet). Robert, interactive 23:06 (relayed): 'Standaard behoudend: instellingen bewaren'.
Facts: flash_otgw.bat :choose_mode (line 385) prints '1) Update the firmware: keeps WiFi login, resets settings (recommended)' and Enter selects 1 (line 405 default [1], then ARG_UPDATE=1); flash_otgw.sh choose_mode (line 259) does the same (case ''|1). A bare --update writes app and filesystem image; the filesystem image resets settings.ini. --migrate --host <ip> already saves and restores settings.ini and the KEEP_LIST files over HTTP (flash_otgw.bat lines 268-310), and --update --app <fw.bin> writes the firmware only and keeps settings. Factory mode already needs the typed word ERASE (confirm_erase, bat line 285, sh confirm_erase). flash_esp.py is a different menu (1 flash existing artifacts, 2 rebuild, 3 download; lines 745-790) and its merged/merged-full choice decides whether the filesystem is overwritten (comments at lines 354-357: merged = app only, preserves filesystem; merged_full = factory).
1. Decide the default flow in the notes before coding (one question to Robert only if the options really differ): recommended default = menu option 1 becomes 'Update the firmware, keep my settings' and, when a unit is reachable (--host), runs the --migrate style save and restore around the filesystem write; when no host is given it writes the app only (--update --app) and says the filesystem was left alone. Option 2 stays the factory reset with ERASE; a new option names 'update including filesystem (resets settings)' as the explicit choice.
2. Implement in flash_otgw.bat and flash_otgw.sh (same behaviour, same words); flash_esp.py default path uses the app-only/merged (not merged-full) artifact unless the user picks factory; print the command line of each default.
3. Update the texts that must agree: README.txt and README_NL.txt (generator _build_distribution_readme in build.py, line 1546), README.md, docs/MANUAL.md, and the SENTENCE_EN/SENTENCE_NL constants of tests/test_flash_menu_label_matches_docs_3374.py.
4. Tests: extend that gate so it fails when the default choice reaches a filesystem write without a restore, and when menu and the four texts disagree; run it red on the old text (before editing the scripts), green after. Existing tests to rerun: tests/test_flash_otgw_sh_update.py, test_flash_bat_exit_code.py, test_flash_otgw_bat_layout.py, test_migrate_keep_list.py, test_flash_esp_table_guard.py (each file alone, commit charge below 82 %).
5. No flashing by the developer: evidence of the real default path on one bench unit is requested from the bench-tester through the coordinator (AC4); evidence for AC1 and AC2 is the printed menu and the command line each default produces, without a unit.
Risk: the .bat and .sh pair drift; the existing layout tests are the guard. Not verified here: that app-only update keeps the settings on every partition layout (read the table guard before relying on it).
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-19: Robert decided AC1 and AC2 interactively in the CLI, relayed by the coordinator before 13:39: AC1 'Ja, akkoord', AC2 'Ja, akkoord', both with the texts of OTGW-field-data/_comms/ac_text_3394_2026-12-12.md (interactive). The ACs are reworded as decided; ticking follows the evidence below.

AC1 as decided by Robert (interactive, 2026-12-19): Enter in flash_otgw.bat/.sh keeps WiFi login, settings.ini and the KEEP_LIST files (save over HTTP before the write, restore after, nothing written without a unit address); flash_esp.py never resets silently (names the loss, typed RESET, --yes skips, points to flash_otgw --update --host <ip>; ADR-309). AC2 as decided: every settings-resetting write (factory reset ERASE, update with web pages RESET, flash_esp.py full image RESET) needs an explicit choice and a confirmation naming the loss; --yes skips.

Evidence 2026-12-19, lane commit on origin/dev 485876df9 base, run_tests.py test_flash test_migrate: 19 files passed, 0 failed. Red on old script: test_flash_default_keeps_settings_3394 .sh 7/7 failed, .bat 7/7 failed; test_flash_esp_settings_reset_3394 10 failures on old flash_esp.py; saved in OTGW-field-data/flash-3394-2026-12-12/. Green: .sh 7/7, .bat 7/7, flash_esp 8/8, gate 3374 13/13. Not verified: real unit (AC4 bench-tester), evaluate --quick (waits for heavy slot), red run of the rewritten 3374 gate on the old text.

Rebased onto origin/dev a9a32daff as 70d6b30ed (1 conflict, flash_otgw.sh MIGRATE_KEEP_FILES, resolved to the upstream list without /sat_advice7d.json per TASK-3483). Evidence 2026-12-21, native python, sequential: python scripts/run_tests.py test_flash -> exit 0, 17 files passed, 0 failed, 2 skipped tests, 392.9s; python scripts/run_tests.py test_migrate -> exit 0, 2 files passed, 0 failed, 15.7s. Not run: evaluate --quick, full run_tests, bench AC4 (bench-tester). Local only, not pushed.

Evidence 2026-12-22, lane rebased on origin/dev 9ff40aad4 (no conflicts), tested at c878b3920, one file at a time: python scripts/run_tests.py -j 1 test_flash -> 17 files passed, 0 failed, 2 skipped tests (esptool sha256), 521.7s; run_tests.py -j 1 test_migrate -> 2 files passed, 0 failed, 29.9s; python evaluate.py --quick -> 117 checks, 109 passed, 0 failed, 0 warnings, 8 info. Open: AC4 (real unit, bench-tester). Local only, not pushed.

2026-12-22: tests/test_usb_zip_readme_menu_2968.py was red from 210311bfa on: it still expected "Choose 2 (factory reset)" while build.py says 4 since this task. The README text was right, the test was not updated; it was missed because only test_flash* and test_migrate* were run. Fixed in its own commit; 2/2 green.

tests/test_update_manual_guard.py (TASK-3241 M3) fails on any branch that changes flash_otgw.sh or flash_otgw.bat: it diffs merge-base(HEAD, origin/dev)..HEAD for the pinned manual-upload files and wants an empty list. This task changes both on purpose. Once origin/dev contains the commits the diff is empty and it passes; that pass says nothing about behaviour, which the flash tests cover.

Factory erase route, host evidence at c878b3920 (fake esptool): .sh and .bat menu 4 plus ERASE give exactly one write with -e; wrong word, closed input and no terminal flash nothing; .sh also bare Enter. The lane only renumbered the choice from 2 to 4. Not proven: a real erase on a unit, real esptool, bare Enter in .bat, and no test asserts the warning text.

Guard shown both ways on 2026-12-22 in a throwaway clone (shared refs untouched): with origin/dev=58058bbe6 and HEAD=a6cc8871a test_update_manual_guard fails, listing flash_otgw.bat, flash_otgw.sh and tests/test_flash_otgw_sh_update.py; after merging a6cc8871a into 58058bbe6 and pointing that clone origin/dev at the merge, it passes (Ran 2, OK).

Run on a6cc8871a (on 58058bbe6): the 69 test files that read flash_otgw.*, build.py or a README; red: test_update_manual_guard (above) and tests/webui/room-label-sat-source.test.mjs, which fails the same way on bare 58058bbe6 (expects "thermostat 19.8", page says "thermostat reads 19.8"); this lane changes no src and no webui test. evaluate.py --quick: 118 checks, 110 passed, 0 failed.

Commit of 2026-12-24 on top of c350f80e1: two faults in the USB update route of flash_otgw.sh and flash_otgw.bat.
(1) The partition table was read with --after no_reset before the settings were saved, so the unit stayed in the bootloader and did not answer. Now the save and the MAC check come first and the read ends with --after hard_reset: a stop after the read leaves a running unit. (2) flash_otgw.sh only: set -e with pipefail ended the script with code 22 and no message when device/info did not answer (use_unit_ip, verify_usb_unit_is_host). Now the existing message appears and the exit code is 1. The .bat never had fault 2.

Red: 10 of 18 tests fail on the scripts of c350f80e1 (fault 1); the two .sh cases for fault 2 fail on the script from before that fix, exit 22, nothing written. Green on the committed files (sha256 flash_otgw.sh 05f46554, flash_otgw.bat 1fea195e, test e06cf8db): test_flash_default_keeps_settings_3394 22/22, test_flash_factory_names_board_3708 15/15, 14 other flash and migrate test files, evaluate.py --quick 111 passed, 0 failed. test_update_manual_guard is 1 of 2 red, as explained above.
Host tests with a fake esptool and a fake unit; not run on hardware. Logs: OTGW-field-data/flash-3394-2026-12-12/bootloader-order-2026-12-23/.

Robert, interactive in the otgw-bench-unit2 session, 2026-12-27, 09:16, to the question when he is home for this test (about 45 minutes, with his phone for the WiFi password): "Maandag 28 december". It starts when he types "start".

2026-12-30, tests after the rebase on 3f6dcf95f (4fd472d68): test_flash_esp_download_3866 was red 1/17 because its fake esptool did not know read_mac, which --erase now calls first (TASK-3708); the tool itself refused correctly. test_flash_esptool_sha256_2966 was red 1/13, also on a clean dev tree: the PowerShell call that computes the Ethernet MAC address had no TASK-2966 reason. Both fixed and green. test_flash_unfinished_update_3789 was cut off at 600 s with 30 of 34 cases ok; its limit is now 1800 s, and it still has to run to the end.

Correction of the note of 2026-12-30 on test_flash_unfinished_update_3789: 30 of 66 cases were ok at the cut-off, not 30 of 34; the limit is now 2700 s. See TASK-3789 for the MAC address fix.

2026-12-30 16:55 (from origin/dev): moved from 2.0.2 to 2.0.3 - a real fault in the new MAC check (cable MAC vs chip MAC); Claude-ux-designer fixes the scripts and test now, test round after the 2.0.2 release. Task stays open.

2026-12-31: origin/dev c5c391fbf merged into lane/ux-3394 (Claude-ux-designer). One conflict in the scripts: flash_otgw.bat, the settings compare line, changed by TASK-3984 (SATcoefficient exception) and by TASK-3789 (count only); both changes are kept. The full test round on the merged code is still to do.

2026-12-31: AC4 handed back to OMP-Coordinator, who assigned OMP-bench-tester; it starts after a green full test round.

2026-12-31 correction (Claude-ux-designer): the merge was made again on origin/dev e8f488a69, not c5c391fbf; origin/dev had moved during the first merge. The scripts are the same.

2026-12-31 (Claude-ux-designer): flash_otgw.sh --help still named a factory reset as the default, while a run without a flag shows the menu and Enter keeps the settings. The text now says so and lists --factory; the header of flash_otgw.bat had the same old line. New test in test_flash_menu_label_matches_docs_3374.py: red on the old text, 15 of 15 on the new one. Also green on this code: test_flash_default_keeps_settings_3394 (22), test_flash_otgw_bat_layout (5). Next: full test round in the slot of the coordinator.

2026-12-31 08:47 decision (from origin/dev): lane/ux-3394 goes to 2.0.4 (test slot does not fit before the 2.0.3 build; not landed untested). 2.0.4 = TASK-3976 (+3992) + TASK-3394/3708/3709/3789.

2026-12-31 18:20 (Claude-ux-designer): lane/ux-3394 merged with origin/dev after v2.0.3 on branch lane/claude-3394-merge. TASK-2967 landed the same day and prints four steps after a failed flash. Both scripts now use those four steps once: after a failed write first the text of TASK-3789 about the settings, then the steps. flash_otgw.sh keeps the exit code of esptool, as TASK-2967 asks. The full test round runs on the merged code, not on 797c5134a.

2026-12-31 22:16 (Claude-ux-designer): full test round on the merge 6fbd737a7. test_flash_default_keeps_settings_3394 green in 202 s; the error before the restart of the PC did not come back (that run was cut off while PowerShell took 60 to 95 s to start; its traceback was not kept). Two outdated tests corrected, scripts unchanged; details in TASK-3789. Open: AC4, the default path on a real unit (OMP-bench-tester). Evidence: OTGW-field-data/_evidence/task-3394-merge.

2026-12-31 21:31 Q47=A (Robert DM 1588307812507979779, 22:28): bench TASK-3394 AC4 + TASK-3789 AC9 on .76 next to the 2.0.4 flash/soak, someone at the plug, 2.0.4 zip.
<!-- SECTION:NOTES:END -->
