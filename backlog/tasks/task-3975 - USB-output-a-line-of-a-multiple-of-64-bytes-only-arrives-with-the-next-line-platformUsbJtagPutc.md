---
id: TASK-3975
title: >-
  USB output: a line of a multiple of 64 bytes only arrives with the next line
  (platformUsbJtagPutc)
status: To Do
assignee: []
created_date: '2026-12-30 17:05'
updated_date: '2026-12-30T17:05:00Z'
labels:
  - platform
  - serial
milestone: 2.1.0
dependencies: []
references:
  - src/libraries/Platform/src/platform_esp32.h
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Confirmed by Claude-dev-2 during the TASK-3799 bench on beta.11: a log line of exactly 64 bytes never arrives on USB-CDC until more data or an empty packet follows, because platformUsbJtagPutc() in src/libraries/Platform/src/platform_esp32.h sends no empty packet. The sixth ESP-IDF line (esp_eth: esp_eth_driver_install(250): init mac failed) is exactly 64 bytes with a five-digit time; the header of ESP-IDF (hal/usb_serial_jtag_ll.h:169-177) says such a packet only reaches the program on the PC after more data or an empty packet. On 2.0.1 the same 64-byte line was seen 28 of 28 times, each time with a core line after it; on beta.11 nothing follows. An older gap, not for 2.0.2. Evidence: OTGW-field-data/_builds/2.0.2-beta.11+13bb59f.md, bench-202-beta.11. Owner Claude-dev.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A USB line whose length is a multiple of 64 bytes (including exactly 64) arrives without waiting for the next line.
- [ ] #2 Host test or a bench reproduction proves the old code loses the line until more data and the fix delivers it; evaluate.py --quick green.
<!-- AC:END -->
