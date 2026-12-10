---
id: TASK-3394
title: >-
  Flash tools default to keeping the settings: factory reset only as an
  explicit, confirmed choice (flash_otgw.bat, flash_otgw.sh, flash_esp.py)
status: To Do
assignee: []
created_date: '2026-12-10T22:11:26Z'
labels:
  - tooling
  - flash
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1326000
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
