---
id: TASK-3394
title: >-
  Flash tools default to keeping the settings: factory reset only as an
  explicit, confirmed choice (flash_otgw.bat, flash_otgw.sh, flash_esp.py)
status: To Do
assignee: []
created_date: '2026-12-10T22:11:26Z'
updated_date: '2026-12-31T08:47:00Z'
labels:
  - tooling
  - flash
milestone: 2.0.4
dependencies: []
priority: medium
ordinal: 1326000
field_updated_at:
  content: '2026-12-27T08:22:22.823Z'
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive 23:06 (relayed by the coordinator): 'Standaard behoudend: instellingen bewaren'. Follow-up of TASK-3374 (menu option 1 label told the truth about settings but the default still resets them when the filesystem image is written). The menu default of the flash tools keeps the settings; a factory reset is only an explicit choice with a confirmation. Owner: none yet. Plan names the files and the test.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The default menu choice of flash_otgw.bat and flash_otgw.sh and the default path of flash_esp.py keep the settings (WiFi login and settings.ini) when the unit is flashed; evidence: the menu printed by both scripts and the command line each default produces (no flash against a unit)
- [ ] #2 A factory reset (filesystem erase) is reachable only through an explicit menu choice or flag and asks for a confirmation that names what is lost; evidence: the same printouts
- [ ] #3 A test or grep gate fails when the default path erases the settings and when the README.txt generator in build.py, README_NL.txt, README.md and docs/MANUAL.md disagree with the menu, red on the old text, green on the fix (the TASK-3374 gate is the starting point)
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
Robert, interactive in the otgw-bench-unit2 session, 2026-12-27, 09:16, to the question when he is home for this test (about 45 minutes, with his phone for the WiFi password): "Maandag 28 december". It starts when he types "start".

2026-12-30 16:55: moved from 2.0.2 to 2.0.3 - a real fault in the new MAC check (cable MAC vs chip MAC); Claude-ux-designer fixes the scripts and test now, test round after the 2.0.2 release. Task stays open.

2026-12-31 08:47 decision: lane/ux-3394 goes to 2.0.4 (test slot does not fit before the 2.0.3 build; not landed untested). 2.0.4 = TASK-3976 (+3992) + TASK-3394/3708/3709/3789.
<!-- SECTION:NOTES:END -->
