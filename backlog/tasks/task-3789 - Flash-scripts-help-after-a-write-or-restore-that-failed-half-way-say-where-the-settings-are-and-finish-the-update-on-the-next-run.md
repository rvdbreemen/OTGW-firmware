---
id: TASK-3789
title: >-
  Flash scripts help after a write or restore that failed half way: say where
  the settings are and finish the update on the next run
status: To Do
assignee:
  - '@otgw-ux-designer'
created_date: '2026-12-23T23:50:34Z'
updated_date: '2026-12-31T21:04:00Z'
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
workflow_history:
  - at: '2026-12-23T23:50:41Z'
    status: To Do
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
- [ ] #1 When esptool fails during the write, both scripts show the message that belongs to the chosen route (F1, F2, F3 or F4 of the plan) and stop with an error code. Test red on the old scripts, green on the new ones.
- [ ] #2 unfinished.txt exists before the first write and is removed only after the restored settings were read back, or when the user chooses the settings on the unit. After a failed write or restore it is still there.
- [ ] #3 Second run after a failed restore: Enter puts back the settings from before the first run, not the defaults. Test red on the old scripts. Equal settings (S2), no terminal (S4, exit code 2) and choice 2 each have a test case.
- [ ] #4 Second run with a unit that does not answer: the script goes on only when the MAC address of the USB board matches the unfinished update (S3). With another board nothing is written.
- [ ] #5 The --migrate route, which also writes the bootloader and the partition table, has its own test case for a failed write and for the second run.
- [ ] #6 No route overwrites or removes an earlier copy, and no value of a setting is printed.
- [ ] #7 When find itself fails while esptool is unpacked, flash_otgw.sh shows the existing message "Extracted archive did not contain an esptool binary."
- [ ] #8 The READMEs in the zip, --help and the manual describe the recovery and --settings-from; the texts of both scripts are equal.
- [ ] #9 Bench: an interrupted write on a test unit, then a second run with the same choice. The settings are equal per key to those from before. The bench-tester chooses the safe way to interrupt.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 16:55: moved from 2.0.2 to 2.0.3 - a real fault in the new MAC check (cable MAC vs chip MAC); Claude-ux-designer fixes the scripts and test now, test round after the 2.0.2 release. Task stays open.

2026-12-31 08:47 decision: lane/ux-3394 goes to 2.0.4 (test slot does not fit before the 2.0.3 build; not landed untested). 2.0.4 = TASK-3976 (+3992) + TASK-3394/3708/3709/3789.

2026-12-31 21:04 Claude-ux test row (lane/claude-3394-merge 6fbd737a7): 6/20 green; 1 red test_flash_unfinished_update_3789 (70/72 green, 1757 s): the 2 red cases are the same outdated test test_enter_puts_back_the_settings_from_before_the_first_run in flash_otgw.sh/.bat expecting '4 of them differ' while the script since TASK-3984 (493cd8a1e, 30-12) reports 3; alone 4 red/3 green. Fix = one number in the test, no script change; Claude-ux commits after the row and reruns the 2 cases. 2.0.4 publication waits on these 2 green.
<!-- SECTION:NOTES:END -->
