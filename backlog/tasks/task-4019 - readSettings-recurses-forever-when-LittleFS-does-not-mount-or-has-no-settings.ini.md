---
id: TASK-4019
title: >-
  readSettings() recurses forever when LittleFS does not mount or has no
  settings.ini
status: In Progress
assignee:
  - '@claude-dev'
created_date: '2027-01-01 01:21'
updated_date: '2027-01-01T18:27:00Z'
labels:
  - bug
milestone: 2.0.5
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Claude-architect 2026-01-01 01:18 (old, also in 2.0.3): readSettings() calls itself without end when LittleFS does not mount or is full without settings.ini (settingStuff.ino:678-686) -> chip stack overflow/panic/reboot loop expected; 1.x has a guard 'if (!writeSettings(show)) return;'. Host test on real code blocks: dev and 57321a2a5 do not end, 1.x does; matches TASK-890. Evidence _evidence/readsettings-recursion-20270101/. Fix: the same guard as 1.x + host test red on the old code. Milestone 2.0.5; does not hold 2.0.4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 readSettings() returns on a failed writeSettings() (same guard as 1.x); a host test is red on the old code and green on the fix.
- [ ] #2 When settings.ini cannot be made, the MQTT unique id is filled if it is empty, and an id already in RAM stays; a host test is red on the old code and green on the fix.
- [ ] #3 When settings.ini was not read at start-up and the filesystem mounts later in the same boot, settings.ini is not overwritten, not sent to anyone and not lost in a filesystem upload until the next start, and a settings change gets a 409. Without a settings.ini, saving works as before. The host test is red on the first version of the fix and green on the final one.
- [ ] #4 On a DIYLESS board in this state the firmware refuses a web restart too, since two messages say to restart and the board would otherwise hang until the power is removed; a test is red on the old code.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-01 16:14 claimed by Claude-dev (lane/task-4019, wt-claude-4019; then TASK-4022).

2027-01-01 16:20 code+host test written (wt-claude-4019, lane/task-4019, base 9f2cf2281; not tested/committed yet); approach agreed: guard as 1.x + fill unique ID; consequence documented: without FS starts on defaults (also no web password; same as 1.x, LAN trusted; not proven on unit); flush every 2 s when dirty already exists (outside task). Post-bench order Claude-dev: 4019 -> 4022 -> 3920 row; Claude-webui: 4008/4015; then landings.

2027-01-01 17:00 AC2 added (approved by coordinator 17:20). AC/test list: _evidence/task-4019/AC-TESTS.md; nothing run yet (after bench klaar). Claude-dev writes the notes/ticks in its lane; leave the task file alone until landing.

2027-01-01 18:19 AC3 added from _evidence/task-4019/docs-voorstel.md (Claude-dev). Docs after landing: release notes 2.0.5, ch07 7.6 point 3 EN + MANUAL.md, h07 NL (UX2 still reads the text). Two follow-up tasks: option B NVS password; settings.ini upload + filesystem update without restart loses the file.

2027-01-01 18:20 TASK-4019 v2 (Claude-dev): host test 10/10 on fix, red on old and v1; 5 mutants red; 45 core + 45 neighbour tests; reviewers Claude-dev22/architect2/dev2 read again; not committed; larger than the 1.x guard: no overwrite, no serving, 409 on change, fs upload refused while not read. No separate build slot; joint 2.0.5 build after landings.

2027-01-01 18:22 UX2 read _evidence/task-4019/docs-voorstel.md: corrections for the release notes and ch07/h07 (do not change settings; installing the zip does replace settings, say so; 'or enter your settings again'; DIYLESS via USB see ch02) and one consistent instruction in the three messages (503/409/upload: 'remove the power for 10 seconds, then try again'). Take over when the TASK-4019 fix lands.

2027-01-01 18:26 second reading complete (Claude-dev2): two points before landing: (1) FSexplorer refuse delete/replace while settings.ini is not read (AC4); (2) on a DIYLESS board the firmware refuses a web restart in this state (AC5) because two messages say to restart and the board would hang until power off (TASK-3709 comment), boiler could burn in between. Other checks (image, flash_otgw, safeboot, serving) OK.
<!-- SECTION:NOTES:END -->
