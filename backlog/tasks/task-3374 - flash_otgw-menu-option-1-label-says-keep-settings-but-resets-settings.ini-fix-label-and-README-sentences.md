---
id: TASK-3374
title: >-
  flash_otgw menu option 1 label says keep settings but resets settings.ini; fix
  label and README sentences
status: To Do
assignee: []
created_date: '2026-12-10T13:18:02Z'
updated_date: '2026-12-10T13:22:21Z'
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
- [ ] #1 Menu option 1 label in flash_otgw.bat and flash_otgw.sh no longer claims settings are kept when the filesystem image is written; says WiFi login kept, settings reset, and names --migrate --host or saving settings.ini first
- [ ] #2 README.txt generator in build.py (menu step and flash-flow text), README_NL.txt, README.md line 33 area and docs/MANUAL.md say the same as the menu
- [ ] #3 A test or grep gate fails when the menu label and the README sentences disagree (red on the old text, green on the fix)
- [ ] #4 Evidence: diff plus the menu printed by both scripts (no flash against a unit)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
User case (anonymous): a tester updated a unit over USB with the flash tool menu and found hostname and settings back at default. The hostname is a setting in settings.ini.

Mapping, NOT RUN, READ ONLY from origin/dev 2026-12-10 (no unit touched, no script executed; there is no dry-run flag): menu choice 1 sets only ARG_UPDATE=1 (flash_otgw.bat:412 in :choose_mode at :384; flash_otgw.sh:268 in choose_mode, Enter also = 1). No --app/--fs is set, so auto-detection picks the firmware image and the littlefs image (bat:524-542; sh:655-668, neither-given branch of the sh read only in part). A filesystem image resets settings.ini (bat:343-345, bat:907, MANUAL.md:353, build.py:1686). Label to fix: bat:392 and sh:265 (sh help :176 says the same). Settings are kept by web /update (OTGW-ModUpdateServer-esp32.h:955-995), by --update --app only (bat:524-526, TASK-1160) and by --migrate --host <ip> (bat:684-760).

Texts that already warn: zip README.txt build.py:1620 and :1686, beta.584 notes line 18, README.md:33 (factory only). Draft sentence, plain English, 2 lines: 'Option 1 keeps your WiFi login but resets your settings, the hostname too. Save settings.ini first, or use --migrate --host <ip> to keep them.' Goes in: the menu line in bat+sh, README.txt step 1 and README_NL.txt (build.py generator), README.md near line 33, MANUAL.md near line 353. Owner: otgw-webui after the Pages lane; scripts, build.py and the README/MANUAL sentences change together so the label-vs-README gate lands in one change.
<!-- SECTION:NOTES:END -->
