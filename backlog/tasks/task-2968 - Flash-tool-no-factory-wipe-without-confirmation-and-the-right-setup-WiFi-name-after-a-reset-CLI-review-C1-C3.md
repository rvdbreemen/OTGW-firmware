---
id: TASK-2968
title: >-
  Flash tool: no factory wipe without confirmation, and the right setup-WiFi
  name after a reset (CLI review C1 C3)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-20T15:35:00Z'
updated_date: '2026-12-03T20:12:00Z'
labels:
  - tools
  - ux
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1100000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the TASK-2963 CLI review (docs/reviews/2026-11-20_ux-cli-tools/README.md, C1 and C3). Related: TASK-2962 (/flash skill, same flash_otgw scripts; one owner). C1: a plain run of flash_otgw.bat or flash_otgw.sh, which is what a double-click gives, runs FACTORY mode (write_flash -e: WiFi credentials and settings erased) right after the summary, with no confirmation (flash_otgw.bat:87, 202-237; flash_otgw.sh:564-580). C3: after a factory reset the gateway opens its setup portal as <hostname>-<MAC with colons> with default hostname OTGW2 (networkStuff.ino:321-332, OTGW-firmware.h:136), for example OTGW2-A4:CF:12:21:B4:F8; the .bat says OTGW-<MAC> (flash_otgw.bat:283-284), the .sh says OTGW-AP (flash_otgw.sh:585), and manual ch02:253 says OTGW-<MAC>.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A run of flash_otgw.bat or flash_otgw.sh without arguments shows a menu (1 update firmware keeping WiFi and settings, 2 factory reset erasing everything, Q quit) and never erases flash without a typed confirmation
- [x] #2 Factory mode, from the menu or explicit arguments, asks the user to type ERASE before esptool runs; a new --yes flag skips the question and the bench automation (scripts/test_flash_automation.py or the bench recipe) uses it
- [x] #3 Both tools name the setup network after a factory reset as OTGW2-<MAC> with the example OTGW2-A4:CF:12:21:B4:F8; no OTGW-AP or OTGW-<MAC> remains for the setup portal; manual ch02:253 fixed the same way (otgw-docs)
- [x] #4 .bat and .sh behave the same; evidence: a transcript of each tool run without a board attached showing the menu and the ERASE prompt (no flash performed)
- [x] #5 Interaction follows docs/reviews/2026-11-25_flash-tool-interaction-spec/README.md: a bare interactive run shows the 1/2/Q menu (Enter = update); a bare run without input exits 2 and flashes nothing
- [x] #6 Factory mode asks for the case-sensitive word ERASE; anything else prints 'Cancelled: nothing was flashed.' and exits 1; --yes (-y) skips only that question; --update and --migrate ask nothing new
- [x] #7 Existing tests (test_flash_otgw_sh_update, test_flash_usb_pid_filter, test_flash_migrate_settings_compare, test_bat_doubleclick_pause) stay green and new tests cover menu, ERASE (right/wrong word, closed stdin) and --yes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-25 otgw-ux-designer: interaction spec with exact texts, exit codes, edge cases and parity rules in docs/reviews/2026-11-25_flash-tool-interaction-spec/README.md. Scripts only, no firmware change. Note: --factory already exists in both tools but equals the default, so a bare run cannot be told from an explicit --factory today; the spec adds a 'mode chosen' notion (--update/--factory/--migrate/--bin/--app/--fs). C2 (pause on double-click) is already built; the pause must also run after a cancelled ERASE or quit.

Built per docs/reviews/2026-11-25_flash-tool-interaction-spec. flash_otgw.sh and flash_otgw.bat: a run without a mode flag (--update --factory --migrate --bin --app --fs) shows the 1/2/Q menu (Enter = 1); Q quits 0; closed input or no terminal exits 2; two invalid answers exit 2. Factory mode asks for the case-sensitive word ERASE after the summary and before esptool; anything else prints 'Cancelled: nothing was flashed.' and exits 1; without a terminal and without --yes it refuses (exit 2, spec text). --yes/-y skips only that question. --update and --migrate paths untouched (bench recipes unchanged: they use --update/--migrate, no caller of a bare or --factory run found in the repo). Closing text names OTGW2-<MAC address> (example OTGW2-A4:CF:12:21:B4:F8); OTGW-AP and OTGW-<MAC> are gone from both tools; the manual (docs/manuals/en/ch02-hardware-setup.md:243,247) already says OTGW2-.

Implementation notes: .sh reads answers from /dev/tty on one fd opened once (override OTGW_FLASH_TTY for tests; a path that cannot be opened = no terminal). .bat reads stdin with set /p; console detection uses powershell [Console]::IsInputRedirected, which swallows a redirected stdin, so the knob OTGW_FLASH_STDIN=1 (tests) skips it and treats stdin as the answers. cmd quirks found: set /p on a PIPE reads one chunk (a second question finds nothing), a FILE as stdin works; an exit /b N inside the 'if ARG_MODE_SET==0 ( call ... )' block came out as exit code 0, so the call sits at top level. NOT verified: Enter alone choosing 1 in the .bat on a real console (a redirected empty line cannot be told from end of input; the code path is: empty answer on a console = 1); a real flash on a unit; the interactive double-click window.

Evidence: tests/test_flash_otgw_menu_erase_2968.py 15 tests (.sh, fake esptool, answers via OTGW_FLASH_TTY): RED on origin/dev flash_otgw.sh (17 failures), GREEN now. tests/test_flash_otgw_bat_questions_2968.py 14 tests (.bat under cmd.exe, compiled fake esptool.exe, answers on stdin file): RED on origin/dev flash_otgw.bat (15 failures), GREEN now. Existing tests green: test_flash_otgw_sh_update 10, test_flash_usb_pid_filter 4, test_flash_migrate_settings_compare 9, test_flash_otgw_bat_layout 3, test_flash_zip_modes 5, test_bat_doubleclick_pause 4 (test_c now expects exit 2 for a bare run without a terminal, it waits as before). evaluate.py --quick 90 passed 0 failed. The transcripts of AC4 are these test runs with the fake esptool (no board attached, empty log = nothing flashed).

Follow-up after the architect read (bf083049e): (1) the USB zip README (build.py EN + NL Quick Start) now says: choose 2 (factory reset) for a NEW or blank board, 1 (update) only for a unit that already runs 2.x, factory reset asks to type ERASE; beta-release-2x SKILL.md:361 says 'menu choice 2 = factory reset, then type ERASE'. Places still saying 'run flash_otgw' without the menu (otgw-docs to review, not changed here): README.md:36-37, docs/manuals/en/ch02-hardware-setup.md:154-174 (+ its NL copy, docs/MANUAL.md:380-381 and :5793). (2) --app/--fs without --update now imply update in .sh and .bat. (3) .bat: when powershell cannot answer, stdin counts as redirected (exit 2), not as a console. Evidence: new tests red on bf083049e (sh 2 failures, bat 3, README 2) and green now (menu_erase 17, bat_questions 17, usb_zip_readme_menu 2); sh_update, zip_modes, doubleclick_pause, bat_layout, test_build, build_staging green; evaluate --quick 90/0.

2026-12-02 dry-run on the flip tip (lane/migrate-fix 4bf290c67): once the flip is in, tests/test_flash_otgw_menu_erase_2968.py and tests/test_flash_otgw_bat_questions_2968.py need partition_table('safeboot2') instead of ('safeboot') (the flip's flash tool refuses a safeboot-layout unit for safeboot2 images). Patch, apply as a fixup when 2968 is rebased on the flip: C:/Users/rvdbr/AppData/Local/Temp/claude/d9c572fbc7f8e9ee/ae417378-0843-459e-aa4b-d8351bc49940/scratchpad/2968-tests-safeboot2.patch (git apply --ignore-whitespace). With it: 17/17 + 17/17 OK on stack+flip. Not committed on the lane: without the flip it would fail.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
2026-12-03 otgw-docs (housekeeping, coordinator order 20:58): all 7 ACs were ticked by the owner with the evidence in the notes (tests/test_flash_otgw_menu_erase_2968.py 15 tests red on old flash_otgw.sh with 17 failures, tests/test_flash_otgw_bat_questions_2968.py 14 tests under cmd.exe, architect follow-up bf083049e). Landed: 7be437c07 is an ancestor of origin/dev c0e1c03b0. Fresh run on origin/dev c0e1c03b0, python -m pytest -q --capture=sys on the 2968 menu/ERASE tests, test_flash_bat_exit_code, test_flash_otgw_sh_update, test_flash_usb_pid_filter, test_flash_migrate_settings_compare and test_flash_otgw_bat_layout: 67 passed in 141.59 s. Not verified here: a real flash on a unit (that is TASK-3232 AC3, bench-tester). Status moved from In Progress to Done because every AC and the evidence hold; no code changed in this edit.
<!-- SECTION:FINAL_SUMMARY:END -->
