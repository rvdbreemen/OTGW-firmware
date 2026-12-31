---
id: TASK-3708
title: >-
  choice 4 names the port and the MAC before the ERASE prompt and refuses when
  more than one candidate board is connected
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-22T11:56:27Z'
updated_date: '2026-12-31T21:15:01Z'
field_updated_at:
  content: '2026-12-31T21:15:01.567Z'
labels: []
milestone: 2.0.4
dependencies:
  - TASK-3394
references:
  - flash_otgw.bat
  - flash_otgw.sh
  - flash_esp.py
priority: medium
type: bug
ordinal: 3678000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Menu choice 4 (factory reset) erases the whole flash of whatever ESP32-S3 esptool finds: with no --port it filters on VID/PID only, and there is no MAC check (verify_usb_host runs for migrate and for update with kept settings only, flash_otgw.bat at 15047a82d). The warning says 'the connected unit' without naming it. On a machine with two S3 boards the wrong unit can be erased, with its WiFi login and settings. The factory path is older than TASK-3394, which only moved it from choice 2 to choice 4. Found while writing the bench steps for TASK-3394; whether it goes into 2.0.0 is Robert's decision.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Choice 4 shows the serial port and the MAC of the board it will erase before the ERASE prompt, and the erase is pinned to that port.
- [x] #2 With more than one candidate board connected and no --port, choice 4 stops before the ERASE prompt and writes nothing.
- [x] #3 A test with a fake esptool is red on the code before the change and green after it, for both criteria above.
- [x] #4 flash_otgw.bat, flash_otgw.sh and flash_esp.py are each checked for this gap; the result per tool is recorded, and each tool that has it is fixed.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert released this task, interactive, before 13:23 on 2026-12-22, as relayed by OTGW Coordinator: "A. Ja, in 2.0.0 (Recommended)". Built on lane/ux-3394 as its own commit; 15047a82d stays the bench sha for the TASK-3394 erase run.

Result per tool: flash_otgw.bat, flash_otgw.sh and flash_esp.py (-e) all had the gap, all three are fixed. .bat and .sh read port and MAC (esptool read_mac, shared with the --host check) before the ERASE question and pin the write to that port; flash_esp.py shows them before RESET/Proceed. More than one candidate without --port, or an unreadable board, writes nothing; --yes skips the question, not this check, so scripts with two boards now need --port.

Evidence 2026-12-22, host with fake esptool: tests/test_flash_factory_names_board_3708.py red on the 15047a82d scripts (Ran 14 tests, FAILED failures=12; the 2 passes are the allowed --port cases), green on the change (Ran 15 tests, OK; one macOS case added after review, red then green). One read-only reviewer found no path that erases the wrong board and two small flash_esp.py points, both fixed. evaluate.py --quick: 117 checks, 109 passed, 0 failed.

Not proven, no real hardware used: real esptool output and port count; whether the pinned port still opens after read_mac resets a fresh 303A:4001 board (it may re-enumerate); --after reset behaviour on macOS and Linux.

2026-12-31: this task file exists only on lane/ux-3394, not on origin/dev; OMP-Docs is told that the id is taken.

2026-12-31 22:16 (Claude-ux-designer): test_flash_factory_names_board_3708 green on the merge 6fbd737a7. test_tools_failure_checklist_open_folder_2967 was red in 2 of 16 cases: its fake esptool gave no MAC address, so the factory reset refused to start, as this task asks. The fake now answers read_mac; 16 of 16 green.
<!-- SECTION:NOTES:END -->
