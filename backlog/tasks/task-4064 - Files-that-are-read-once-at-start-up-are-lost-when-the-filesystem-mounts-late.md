---
id: TASK-4064
title: >-
  Files that are read once at start-up can be lost when the filesystem mounts
  late or a file does not open
status: To Do
assignee:
  - '@claude-dev-22'
created_date: '2027-01-02 02:16'
updated_date: '2027-01-02T02:17:00Z'
labels:
  - firmware
milestone: 2.2.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by reading the code during TASK-4056 (dev 2ca952489). Never seen on a unit. (1) Late mount: these files are read only in setup(); when the filesystem mounts later in the same boot they are not read again. /ot-thermo.json and /ot-boiler.json: saveOtSupportFilesIfDirty() writes them again by itself; what earlier boots learned is lost and has to be learned again. /sat_markers.json: the first marker a user adds in that boot replaces all old markers. /dallas_labels.ini: not overwritten by itself (s_dlUnread holds back the default names, sensors_ext.ino:233); the names stay away for that boot and a label change by the user replaces the file. (2) A file that is there but does not open: LittleFS.exists() of the Arduino core (3.3.5, vfs_api.cpp:89) opens the file itself, so it also answers false when there is no memory or no free file slot. sensors_ext.ino:83: labels then count as missing and the default names can replace the user's names. settingStuff.ino:708: settings.ini then counts as missing and is created with defaults - only when the write right after succeeds; otherwise settingsNotRead protects the file (TASK-4019). Line 726 related: when the open fails after exists() said yes, the next flush writes the defaults (TASK-1495). Milestone 2.2.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test shows for each file in part 1 what happens after a late mount: red on the old code where data is lost, green with the fix.
- [ ] #2 For settings.ini and /dallas_labels.ini a host test with an exists() that behaves like the core shows that a file that does not open is not replaced by defaults, or the task records why this case is accepted.
- [ ] #3 A new unit without these files still starts normally and creates them.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 02:17 priority set to medium (larger consequence), 2.2.0; text includes: /dallas_labels.ini is not overwritten by itself after a late mount (default names held back); settings.ini via settingStuff.ino:708 (a file that does not open is seen as missing; if the write right after succeeds, defaults are written; only read, never seen on a unit).
<!-- SECTION:NOTES:END -->
