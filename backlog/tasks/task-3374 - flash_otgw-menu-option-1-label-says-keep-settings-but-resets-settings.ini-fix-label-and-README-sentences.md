---
id: TASK-3374
title: >-
  flash_otgw menu option 1 label says keep settings but resets settings.ini; fix
  label and README sentences
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T13:18:02Z'
updated_date: '2026-12-10T16:40:41Z'
labels:
  - docs
  - flash-tool
  - tester-support
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1312000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
User case: a tester updated a unit over USB with the flash tool menu (option 1) and found hostname and settings back at default. Cause read from origin/dev: menu option 1 is labelled 'Update the firmware, keep my WiFi and settings (recommended)' (flash_otgw.bat:392, flash_otgw.sh:265, sh help :176). Choice 1 only sets ARG_UPDATE=1 (bat:412, sh:268) with no --app/--fs; bare --update auto-picks app AND filesystem image (bat:524-542, sh:655-668), and a filesystem image replaces LittleFS and resets settings.ini (bat:38-45, bat:343-345 summary, bat:907 help, docs/MANUAL.md:353, build.py:1686). Hostname lives in settings.ini (MANUAL.md:2246). Settings are kept by: web /update (OTGW-ModUpdateServer-esp32.h:955-995), --update --app only, or --migrate --host <ip> (bat:684-760). The zip README.txt (build.py:1620, :1686) and beta.584 notes line 18 do warn, the menu text contradicts them. Not run on a unit; mapping read from code. Scripts and docs only: no src/, no version bump. Owner: otgw-webui after the Pages lane (coordinator assigns); README.md and MANUAL sentences may be done by otgw-docs.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Menu option 1 label in flash_otgw.bat and flash_otgw.sh no longer claims settings are kept when the filesystem image is written; says WiFi login kept, settings reset, and names --migrate --host or saving settings.ini first
- [x] #2 README.txt generator in build.py (menu step and flash-flow text), README_NL.txt, README.md line 33 area and docs/MANUAL.md say the same as the menu
- [x] #3 A test or grep gate fails when the menu label and the README sentences disagree (red on the old text, green on the fix)
- [x] #4 Evidence: diff plus the menu printed by both scripts (no flash against a unit)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
User case (anonymous): a tester updated a unit over USB with the flash tool menu and found hostname and settings back at default. The hostname is a setting in settings.ini.

Mapping, NOT RUN, READ ONLY from origin/dev 2026-12-10 (no unit touched, no script executed; there is no dry-run flag): menu choice 1 sets only ARG_UPDATE=1 (flash_otgw.bat:412 in :choose_mode at :384; flash_otgw.sh:268 in choose_mode, Enter also = 1). No --app/--fs is set, so auto-detection picks the firmware image and the littlefs image (bat:524-542; sh:655-668, neither-given branch of the sh read only in part). A filesystem image resets settings.ini (bat:343-345, bat:907, MANUAL.md:353, build.py:1686). Label to fix: bat:392 and sh:265 (sh help :176 says the same). Settings are kept by web /update (OTGW-ModUpdateServer-esp32.h:955-995), by --update --app only (bat:524-526, TASK-1160) and by --migrate --host <ip> (bat:684-760).

Texts that already warn: zip README.txt build.py:1620 and :1686, beta.584 notes line 18, README.md:33 (factory only). Draft sentence, plain English, 2 lines: 'Option 1 keeps your WiFi login but resets your settings, the hostname too. Save settings.ini first, or use --migrate --host <ip> to keep them.' Goes in: the menu line in bat+sh, README.txt step 1 and README_NL.txt (build.py generator), README.md near line 33, MANUAL.md near line 353. Owner: otgw-webui after the Pages lane; scripts, build.py and the README/MANUAL sentences change together so the label-vs-README gate lands in one change.

Implemented 2026-12-10 17:38 (lane lane/ba-flashlabel on origin/dev f00946079; scripts, build.py and docs only, no src/, no bump).

Change: flash_otgw.bat and flash_otgw.sh print for option 1: '1) Update the firmware: keeps WiFi login, resets settings   (recommended)' plus two lines 'To keep your settings, save http://<device>/settings.ini first, or use --migrate --host <ip> instead.'; the menu line in both help texts says 'resets settings' too. build.py: the zip README.txt (EN) and README_NL.txt (NL) carry 'Option 1 keeps your WiFi login but resets your settings (hostname too). Save settings.ini first, or use --migrate --host <ip> to keep them.' (NL: 'Optie 1 behoudt je WiFi-login, maar zet je instellingen terug naar de standaardwaarden (de hostnaam ook). Bewaar eerst settings.ini, of gebruik --migrate --host <ip> om ze te houden.'). Same sentence in README.md (update-route bullet), in docs/manuals/en/ch02-hardware-setup.md (docs/MANUAL.md is generated from it: scripts/build_manual.py, --check clean) and in the Dutch manual docs/manuals/nl/h02-hardware-installatie.md (formal 'u'). The two tests that pinned the old label (test_flash_otgw_bat_questions_2968, test_flash_otgw_menu_erase_2968) now pin the new one.

Gate (AC3): tests/test_flash_menu_label_matches_docs_3374.py, 13 tests. It reads the label from both scripts and the sentences from the zip README.txt (both languages, through the real builders), README.md, MANUAL.md and the Dutch manual. Red on the old text: 14 failures in 10 of 12 tests (the old label lacks 'keeps WiFi login', 'resets settings', 'settings.ini' and '--migrate --host'; every doc lacks the sentence; the old 'keeps WiFi and settings' claim is found in bat, sh and the sh help); the two tests that were green on the old text are the pins 'bat and sh print the same option 1' and '80 columns'. The 13th test (Dutch manual) was added later: old h02 has 0 matches of the sentence, new 1. Green after: 13/13.

Menu as both scripts print it (read with the gate's parser, max 73 columns, identical in bat and sh):
   1) Update the firmware: keeps WiFi login, resets settings   (recommended)
      To keep your settings, save http://<device>/settings.ini first, or use
      --migrate --host <ip> instead.

Gates on the edited tree: python scripts/run_tests.py --no-host flash_menu_label flash_otgw usb_zip_readme manual_generated docs_no_em_dash flash_bat flash_esp flash_migrate flash_usb test_build = 27 files passed, 0 failed, 0 timeout, 319.6 s; python evaluate.py --quick = 104 passed, 0 failed, health 100.0 %.

Not run: no flash script was started against a unit and none by hand (no dry-run flag exists). The menu text is read with the gate's parser; test_flash_otgw_menu_erase_2968 (17 tests) and test_flash_otgw_bat_questions_2968 (17 tests) run the real scripts with a fake esptool and no unit, and assert the new label in their output.

Not verified: --migrate --host on a unit that already has the current layout was not run by me. Read from the code: migrate_flow in flash_otgw.sh has no layout check, it saves settings.ini over HTTP, writes the migrate images around NVS and restores and compares the file; the public beta.584 notes already advise the same step. The bench-tester can confirm it on a unit.

Left unchanged on purpose: dated records that quote the old label (docs/releases/RELEASE_NOTES_2.0.0-beta.535.md, docs/reviews/2026-11-20_ux-cli-tools/README.md, docs/reviews/2026-11-25_flash-tool-interaction-spec/README.md:28). '(recommended)' and Enter = 1 are unchanged: option 1 still resets the settings by default; whether it should stay the recommended default is Robert's call.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Landed on origin/dev in the push f00946079..f85501695 (2026-12-10 17:40, one push HEAD:dev, coordinator OK 17:40; git rev-parse --short HEAD = f85501695, git ls-remote origin refs/heads/dev = f85501695b4fb34db906721cf220a2b14c0f1893, git cherry origin/dev HEAD = empty). One commit, f85501695; scripts, build.py, docs and tests only, no src/, no bump.

AC1: flash_otgw.bat and flash_otgw.sh print for menu option 1 '1) Update the firmware: keeps WiFi login, resets settings   (recommended)' and under it 'To keep your settings, save http://<device>/settings.ini first, or use --migrate --host <ip> instead.' The menu line of both help texts says 'resets settings'. Evidence: the printed lines read with the gate's parser (identical in bat and sh, 73 columns at most) and test_flash_otgw_menu_erase_2968 (17 tests) plus test_flash_otgw_bat_questions_2968 (17 tests), which run the real scripts with a fake esptool and no unit and assert the new label in the output.

AC2: the sentence 'Option 1 keeps your WiFi login but resets your settings (hostname too). Save settings.ini first, or use --migrate --host <ip> to keep them.' is in the zip README.txt and, in Dutch, in README_NL.txt (both from build.py, step 2 of the Quick Start), in README.md (update-route bullet), in docs/manuals/en/ch02-hardware-setup.md with the generated docs/MANUAL.md (build_manual.py --check clean), and in the Dutch manual h02 (formal 'u'; the coordinator kept it).

AC3: tests/test_flash_menu_label_matches_docs_3374.py (13 tests) reads the label of both scripts and the sentences of the README builders, README.md and both manuals. Red on the old text: 14 failures in 10 of 12 tests; the Dutch manual test (added later) finds 0 matches in the old h02 and 1 in the new. Green now: 13/13.

AC4: diff and printed menu are in the notes of this task; no flash script was run against a unit.

Gates: python scripts/run_tests.py --no-host flash_menu_label flash_otgw usb_zip_readme manual_generated docs_no_em_dash flash_bat flash_esp flash_migrate flash_usb test_build = 27 files passed, 0 failed, 0 timeout, 319.6 s; python evaluate.py --quick = 104 passed, 0 failed, health 100.0 %.

Not verified: --migrate --host on a unit that already has the current layout was not run by this session. Read from the code (migrate_flow in flash_otgw.sh has no layout check; it saves settings.ini over HTTP, writes the migrate images around NVS, restores and compares); the public beta.584 notes advise the same step. The coordinator routes a bench-tester check of it.

Open for Robert (the coordinator put the question to him): option 1 is still '(recommended)' and the default on Enter although it resets the settings. Not changed here.
<!-- SECTION:FINAL_SUMMARY:END -->
