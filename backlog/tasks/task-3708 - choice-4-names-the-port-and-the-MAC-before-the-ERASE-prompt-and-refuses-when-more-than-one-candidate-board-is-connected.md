---
id: TASK-3708
title: >-
  choice 4 names the port and the MAC before the ERASE prompt and refuses when
  more than one candidate board is connected
status: To Do
assignee: []
created_date: '2026-12-22T11:56:27Z'
labels:
  - needs-maintainer-ok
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
- [ ] #1 Choice 4 shows the serial port and the MAC of the board it will erase before the ERASE prompt, and the erase is pinned to that port.
- [ ] #2 With more than one candidate board connected and no --port, choice 4 stops before the ERASE prompt and writes nothing.
- [ ] #3 A test with a fake esptool is red on the code before the change and green after it, for both criteria above.
- [ ] #4 flash_otgw.bat, flash_otgw.sh and flash_esp.py are each checked for this gap; the result per tool is recorded, and each tool that has it is fixed.
<!-- AC:END -->
