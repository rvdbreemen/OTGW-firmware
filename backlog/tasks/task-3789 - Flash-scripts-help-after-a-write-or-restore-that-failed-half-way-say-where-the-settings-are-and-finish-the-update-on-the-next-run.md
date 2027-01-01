---
id: TASK-3789
title: >-
  Flash scripts help after a write or restore that failed half way: say where
  the settings are and finish the update on the next run
status: In Progress
assignee:
  - '@otgw-ux-designer'
created_date: '2026-12-23T23:50:34Z'
updated_date: '2027-01-01T08:52:00Z'
labels:
  - tooling
  - ux
milestone: 2.0.4
dependencies:
  - TASK-3394
references:
  - TASK-2967
priority: medium
ordinal: 3745000
field_updated_at:
  status: '2026-12-31T00:18:41.943Z'
  content: '2026-12-31T21:16:01.624Z'
workflow_history:
  - at: '2026-12-23T23:50:41Z'
    status: To Do
  - at: '2026-12-31T00:18:41Z'
    from: To Do
    status: In Progress
  - at: '2026-12-31T21:14:56Z'
    checked: {ac: [1, 2, 3, 4, 5, 6, 7, 8]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
When a USB write stops half way, flash_otgw.bat and flash_otgw.sh do not say where the saved settings are or how to go on. A second run can then save the default settings and put those back. This follows from reading the code; it was not seen on a unit.

Robert, interactive 2026-12-23, answered 23:37 (coordinator session): "A: script helpt (Recommended)". Option A: the script remembers an unfinished update (unfinished.txt with the MAC address, next to the saved copy) and uses the first copy on the next run.

Source with all message texts (F1 to F4, R1, S1 to S4): OTGW-field-data/_comms/plan-flash-write-failed_2026-12-23.md (local). Its line numbers are of lane/ux-3394, so TASK-3394 comes first.

TASK-2967 criterion 1 prints a checklist at the same place, after a failed write. Make it one message, not two.

Tools only, no firmware. The scripts recognise a unit by its MAC address, never by its IP address or by guessing whether settings are defaults. Copies made by older script versions have no unfinished.txt and are not recognised.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 When esptool fails during the write, both scripts show the message that belongs to the chosen route (F1, F2, F3 or F4 of the plan) and stop with an error code. Test red on the old scripts, green on the new ones.
- [x] #2 unfinished.txt exists before the first write and is removed only after the restored settings were read back, or when the user chooses the settings on the unit. After a failed write or restore it is still there.
- [x] #3 Second run after a failed restore: Enter puts back the settings from before the first run, not the defaults. Test red on the old scripts. Equal settings (S2), no terminal (S4, exit code 2) and choice 2 each have a test case.
- [x] #4 Second run with a unit that does not answer: the script goes on only when the MAC address of the USB board matches the unfinished update (S3). With another board nothing is written.
- [x] #5 The --migrate route, which also writes the bootloader and the partition table, has its own test case for a failed write and for the second run.
- [x] #6 No route overwrites or removes an earlier copy, and no value of a setting is printed.
- [x] #7 When find itself fails while esptool is unpacked, flash_otgw.sh shows the existing message "Extracted archive did not contain an esptool binary."
- [x] #8 The READMEs in the zip, --help and the manual describe the recovery and --settings-from; the texts of both scripts are equal.
- [ ] #9 Bench: an interrupted write on a test unit, then a second run with the same choice. The settings are equal per key to those from before. The bench-tester chooses the safe way to interrupt.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Commit note (otgw-ux-designer, 2026-12-24): flash_otgw.bat read a negative exit code (a program that crashes or is killed) as success, because batch 'if errorlevel 1' means 1 or higher. After a crash of esptool the factory reset printed 'Flash complete'; after a crash of PowerShell the settings counted as restored without a comparison. Fixed for esptool (3 places), curl (2), tar, fc and the comparison. The checks after own subroutines stay: these return 0 to 3 only. Both faults: whole-script test red on e504b389c, green on the fix.

SHA-256 check of the esptool download: not affected. The script compares the text of certutil with the pinned hash, not an exit code. Measured with the real lines of the script and a certutil that crashes (no output, header only, half a hash): exit code 1, download deleted, nothing extracted.

2026-12-30: a gateway on a network cable gives the MAC address derived from the chip MAC (bit 0x02 set), esptool reads the chip MAC. The check before the restore compared them literally, so the settings were not put back (flash_otgw.sh and .bat), and flash_otgw.bat could not finish an interrupted update of such a gateway. Found by test_flash_usb_host_mac_3258. The chip MAC is now the identity in both scripts and in unfinished.txt; the derived address is accepted. Evidence: 3 new tests for both scripts; on the scripts of 0a99d5802 4 of 6 red (the 2 that refuse another gateway stay green), on the fix 6 of 6 green; the red case of test_flash_usb_host_mac_3258 is green. Next step: full run of test_flash_unfinished_update_3789 (now 37 cases per the shared class and its shells), test_flash_usb_host_mac_3258 and the other tests of the two scripts, after the 2.0.2 release. AC9 (bench) stays open. Moves to 2.0.3 (OMP-Coordinator, 17:55).

Correction: test_flash_unfinished_update_3789 has 72 cases (36 per script). The run that was cut off at 600 s had 30 of the then 66 cases ok, not 30 of 34. Its limit in run_tests.py is now 2700 s; expect about 25 minutes.

2026-12-30 16:55 (from origin/dev): moved from 2.0.2 to 2.0.3 - a real fault in the new MAC check (cable MAC vs chip MAC); Claude-ux-designer fixes the scripts and test now, test round after the 2.0.2 release. Task stays open.

2026-12-31: origin/dev c5c391fbf merged into lane/ux-3394 (Claude-ux-designer). One conflict in the scripts: flash_otgw.bat, the settings compare line, changed by TASK-3984 (SATcoefficient exception) and by TASK-3789 (count only); both changes are kept. The full test round on the merged code is still to do.

2026-12-31: AC1 to AC8 stay open until the full test round on the merged code is green. AC9 handed back to OMP-Coordinator, who assigned OMP-bench-tester (units on WiFi, none on a network cable); it starts after that round.

2026-12-31 correction (Claude-ux-designer): the merge was made again on origin/dev e8f488a69, not c5c391fbf; origin/dev had moved during the first merge. The scripts are the same.

2026-12-31 08:47 decision (from origin/dev): lane/ux-3394 goes to 2.0.4 (test slot does not fit before the 2.0.3 build; not landed untested). 2.0.4 = TASK-3976 (+3992) + TASK-3394/3708/3709/3789.

2026-12-31 18:20 (Claude-ux-designer): lane/ux-3394 merged with origin/dev after v2.0.3 on branch lane/claude-3394-merge. TASK-2967 landed the same day and prints four steps after a failed flash. Both scripts now use those four steps once: after a failed write first the text of TASK-3789 about the settings, then the steps. flash_otgw.sh keeps the exit code of esptool, as TASK-2967 asks. The full test round runs on the merged code, not on 797c5134a.

2026-12-31 22:16 (Claude-ux-designer): full test round on the merge 6fbd737a7: 33 items (32 test files and evaluate.py --quick), 30 green at once. test_flash_unfinished_update_3789: 72 cases in 1757 s, no timeout, 70 green; 2 red = one test in both scripts, because the test still expected '4 of them differ'. Since TASK-3984 the one-time reset of SATcoefficient to 2.0 is no difference for a file from before SATcurvereset202, so 3 is right. The test is corrected, the scripts are unchanged; both cases green after it. The other 70 were not run again. test_update_manual_guard is red until this branch is on dev (it compares the flash scripts with origin/dev). Evidence: OTGW-field-data/_evidence/task-3394-merge.

AC1 to AC8 ticked. AC1: test_failed_write_* and test_failed_factory_reset. AC2: test_marker_exists_during_the_write, test_a_unit_that_does_not_come_back, test_choice_2. AC3: test_enter_puts_back, test_equal_settings, test_no_terminal, test_choice_2. AC4: test_a_unit_that_gives_no_settings, test_another_board_or_two_boards. AC5: test_migrate_failed_write_and_second_run. AC6: test_a_folder_of_the_same_second and the check on values in the output. AC7: test_a_find_that_fails. AC8: test_flash_menu_label_matches_docs_3374 and reading build.py, --help and the three manuals. Red on the old scripts (e5af28d3a): OTGW-field-data/flash-3789-2026-12-24, the two old_test logs. Open: AC9, a real unit; nothing was run on hardware.

2026-12-31 21:04 Claude-ux test row (lane/claude-3394-merge 6fbd737a7): 6/20 green; 1 red test_flash_unfinished_update_3789 (70/72 green, 1757 s): the 2 red cases are the same outdated test test_enter_puts_back_the_settings_from_before_the_first_run in flash_otgw.sh/.bat expecting '4 of them differ' while the script since TASK-3984 (493cd8a1e, 30-12) reports 3; alone 4 red/3 green. Fix = one number in the test, no script change; Claude-ux commits after the row and reruns the 2 cases. 2.0.4 publication waits on these 2 green.

2026-12-31 21:53 Q48 answer (Robert): 'Ik doe dat' - he himself, after the 75-min soak between run 1 and run 2 (AC9 interrupted write and second run).

2026-01-01 00:53 Robert chooses AC9 TOMORROW (DM 1588359401821970433 'Morgen'); .76 stays free on 2.0.4; 2.0.4 publication waits on AC9 tomorrow + 169 web tests + test row.

2027-01-01 08:50 WAIVER AC9 per Robert DM 1588478950055616704: '1. Nee. Kan het zonder.' + '3. Go anyway. We gaan zonder testen verder.' Risk: recovery of an aborted USB write not tested on a real unit. Follow-up: TASK-4019; recorded in release Known limits. 2.0.4 published without AC9.
<!-- SECTION:NOTES:END -->
