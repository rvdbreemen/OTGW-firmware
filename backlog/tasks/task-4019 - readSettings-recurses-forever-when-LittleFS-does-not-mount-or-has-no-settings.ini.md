---
id: TASK-4019
title: >-
  readSettings() recurses forever when LittleFS does not mount or has no
  settings.ini
status: In Review
assignee:
  - '@claude-dev'
created_date: '2027-01-01T01:21:00Z'
updated_date: '2027-01-02T08:31:49Z'
field_updated_at:
  status: '2027-01-02T03:19:02.345Z'
  content: '2027-01-02T08:31:49.566Z'
labels:
  - bug
milestone: 2.0.5
dependencies: []
priority: high
workflow_history:
  - at: '2027-01-01T19:53:46Z'
    checked: {ac: [1, 2, 3, 4]}
  - at: '2027-01-02T03:19:02Z'
    from: In Progress
    status: In Review
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by Claude-architect 2026-01-01 01:18 (old, also in 2.0.3): readSettings() calls itself without end when LittleFS does not mount or is full without settings.ini (settingStuff.ino:678-686) -> chip stack overflow/panic/reboot loop expected; 1.x has a guard 'if (!writeSettings(show)) return;'. Host test on real code blocks: dev and 57321a2a5 do not end, 1.x does; matches TASK-890. Evidence _evidence/readsettings-recursion-20270101/. Fix: the same guard as 1.x + host test red on the old code. Milestone 2.0.5; does not hold 2.0.4.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 readSettings() returns on a failed writeSettings() (same guard as 1.x); a host test is red on the old code and green on the fix.
- [x] #2 When settings.ini cannot be made, the MQTT unique id is filled if it is empty, and an id already in RAM stays; a host test is red on the old code and green on the fix.
- [x] #3 When settings.ini was not read at start-up and the filesystem mounts later in the same boot, settings.ini is not overwritten, not sent to anyone and not lost in a filesystem upload until the next start, and a settings change gets a 409. Without a settings.ini, saving works as before. The host test is red on the first version of the fix and green on the final one.
- [x] #4 On a DIYLESS board in this state the firmware refuses a web restart too, since two messages say to restart and the board would otherwise hang until the power is removed; a test is red on the old code.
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

2027-01-01 Claude-dev. Fix, part 1: readSettings() returns when writeSettings() fails, the same guard as 1.x (5264568c8). One line more than 1.x: the MQTT unique id is filled on that path. It has no default in RAM and MQTT is on by default, so without it the unit would publish under a topic without an id.

Fix, part 2 (found by Claude-dev-22, Claude-architect2 and Claude-dev2 in the review of part 1): part 1 lets the boot go on, and later boot steps mount the filesystem again. When that works, the user's settings.ini is on flash while RAM holds defaults. applyLegacyPinDefaults(), the flush or a change by the user then wrote those defaults over it, and the file could be read, deleted or replaced without a login, because the password in RAM is empty. Now settingsNotRead remembers that the file was not read. While it is set and settings.ini exists: writeSettings() writes nothing (also not the copy in NVS), a settings change gets a 409, reading or deleting settings.ini, settings.tmp or settings.upl gets a 503, an upload over it gets a 400, and a filesystem upload is refused before anything is touched, because its restore writes settings.ini from RAM. The next start reads the file. When there is no settings.ini, the first write makes it and clears the flag.

Also: setup() tries the mount a second time before readSettings(); checklittlefshash() already did that a few lines later, too late for the settings. And the board mode is read from the unread file, so a DIYLESS board still gets no software restart (ADR-370).

Consequence 1: a unit that cannot read its filesystem now starts on the defaults instead of restarting without end. So: no web password, DHCP instead of a fixed IP address, the default host name, the default MQTT broker without a user, SAT off, board mode auto. Nothing changes for a unit that can read its settings.ini.

Consequence 2, existing code and outside this task: on such a unit applyLegacyPinDefaults() moves the default pins, its write fails and it marks the settings dirty. The flush then tries to write every 2 s. Without a mounted filesystem that costs log lines; on a full filesystem each try also writes flash.

Consequence 3, existing code and outside this task: on a full filesystem without a settings.ini, writeSettings() puts the default name and an empty password in NVS (for safeboot) before it knows that the write failed. OMP-Coordinator decided on 2027-01-01 to leave the NVS copy as it is in this task (option A); using it as a fallback (option B) is a task of its own.

Known limits: (a) When both mounts fail at every start and a later one works every time, a restart does not help; telnet q reads the settings again and ends the state. (b) In the first 10 s after a late mount a settings change can still get a 200 and is then not saved. (c) A filesystem image that holds a settings.ini of its own (from before TASK-1920) keeps that file when the filesystem did not mount before the upload.

Not changed: a settings.ini that exists but does not open, or is empty, is still written again from RAM (TASK-1495, pinned by test_fs_update_keep). The case that does not open is TASK-4043.

Not proven: a late mount was never seen on a real unit, and the rest of the boot without a filesystem was only read in the code. Build, image size and static RAM are not checked in this lane.

Evidence on 2.0.5-beta.13, base 61daae994, 2027-01-01 20:47-20:52: tests/test_read_settings_no_filesystem_4019.py 13 of 13 green (MSVC). On the source from before this task tests 1, 2, 5 to 9 and 11 to 13 are red, with only the guard of 1.x tests 6, 8, 9, 11 and 13. Eight mutants, each one line taken out or switched off, are all red. python evaluate.py --quick: 119 passed, 0 failed, 1 warning. AC 1: tests 1, 2, 3, 4 and 12. AC 2: tests 1, 2 and 5. AC 3: tests 6 to 11; 9, 10 and 11 read the source, among them the filesystem upload. AC 4: test 13, with the real restartNeedsPowerCut(); that every restart asks it is pinned by test_diyless_no_restart_3709. Second readings: Claude-dev2, Claude-dev-22 and Claude-architect2 agree. Raw output: OTGW-field-data/_evidence/task-4019/.

Build of 7401f0f08 (2.0.5-beta.13), 2027-01-01 21:07-21:22 through build.bat: completed successfully. Static internal RAM 197720 B (.iram0.text 92868, .dram0.data 30564, .dram0.bss 74288), the same as the limit, scripts/check_static_ram.py OK, delta 0. App image 2324992 B, sha256 5730eda588fe61a1, 95.9 % of its slot: 1136 B more than 2.0.5-beta.8+21b9378 (2323856 B), which has the same C++ source as the base of this lane apart from the version lines. That is above 1024 B, so ADR-390 asks for the agreement of the coordinator. Not done: a run on a real unit.

Landed on dev on 2027-01-01: the fix as 7627ecdca (2.0.5-beta.14; the same change as 7401f0f08, apart from the version lines and one hyphen in a comment), the documentation as f302c7cc2.

Test row on dev source 4768583e2, the same source as 2ca952489 (only CHANGELOG.md differs), 2027-01-01 21:57 to 2027-01-02 04:12, MSVC, one file at a time: 118 files, all green. On the first run 7 files were red. They compile functions cut out of the firmware and had no stub for the new names (settingsFileUnread, settingsNotReadYet, settingsNotRead). Two more, test_settings_atomic_write and test_diyless_no_restart_3709, got the stub before their first run in this row. Only test files changed for this, no firmware.

Skipped in that row, 5 cases: test_migrate_settings_upload_guard with saved settings files of real units, run apart on 2027-01-02 04:14 and green; two cases of test_capture_tool that only run on Linux or macOS; one of test_sat_autotune_removed, whose function no longer exists; one opt-in comparison of test_sat_curve_selftune with the source from before TASK-1881.

Build 2.1.0-beta.2+2ca9524: app image 2328032 B, static internal RAM 197784 B (limit 197792 B). Image growth of this task 1136 B, agreed by OMP-Coordinator on 2027-01-01 21:26, recorded in scripts/flash_allowances/TASK-4019.json.

Bench by OMP-bench-tester on both boards. Build 2.1.0-beta.2+4768583: the message that settings.ini was not read at start-up did not appear in the logs of the main run. Build 2.1.0-beta.2+2ca9524: 224 of 224 settings kept over the update from 2.0.4, soak of 75 minutes on each board without a restart. Not proven on a board: a filesystem that cannot be read at start-up, and a late mount.

In Review from the landing of the test commit 042495a67 (OMP-Coordinator, 2027-01-02 04:18). Done needs a field signal: a named public beta that carries the fix, and a signal from the field on that beta that was read back and is quoted here. The red/green test is there. Not proven on a board, and not covered by a signal from a unit that starts normally: a filesystem that cannot be read at start-up, and a mount that works only later in the same boot.

2027-01-02 03:18 TASK-4019 ready: lane/task-4019-tests @ 042495a67 (1 commit above 2ca952489, no src change). Test output: 118 files / 1935 green, 5 skipped; evaluate 121/0; ACs 4/4. Risk: 7 host tests do not compile until the commit is on dev. After landing status In Review (waiting for field signal), NOT Done.

2027-01-02 03:19 Claude-dev: after 07:00 and coordinator's word, land two commits from lane/task-4019-tests (wt-claude-4019, above 2ca952489) in order: 042495a67 test(settings) stubs + image growth recorded [no src], 86d7d5654 chore(backlog) TASK-4019 In Review waits for field signal [docs]. Together: test stubs, two files in scripts/flash_allowances, task notes, .wolf lessons, status In Review. No src change -> no bump, no new build. Architect2 still reading 042495a67. Possible conflict: .wolf/buglog.json and .wolf/do-not-repeat.md (append both sides; give bug-8739 a free number if taken).
<!-- SECTION:NOTES:END -->
