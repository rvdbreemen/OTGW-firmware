---
id: TASK-3229
title: >-
  Docs: 2.x Serial rule names USB CDC and UART0 (PIC); firmware-coding 4MB table
  says 2368K/640K
status: Done
assignee:
  - '@claude'
created_date: '2026-12-03T19:01:00Z'
updated_date: '2026-12-03T19:05:00Z'
labels:
  - docs
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1231000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On 2.x Serial is USB CDC (ARDUINO_USB_CDC_ON_BOOT=1, platformio.ini:174/272/303) and the PIC link is OTGWSerial on UART0 (OTGWSerial.cpp:880-889); the rule 'never write to Serial, it is the PIC link' is 1.x text. Reword in the shared core block (CLAUDE.md, AGENTS.md, .github/copilot-instructions.md) and AGENTS.md:64/220, firmware-coding.md:141; fix firmware-coding.md 4MB table (2240K/768K at 0x330000 -> 2368K/640K at 0x350000, partitions_otgw_esp32.csv). debugStuff.h comment left out (src/, needs a bump). Coordinator order 2026-12-03 20:05.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Core block identical in the three files and tests/test_adr_governance.py passes
- [x] #2 firmware-coding.md 4MB line matches partitions_otgw_esp32.csv
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: Firmware rules line identical in CLAUDE.md, AGENTS.md, .github/copilot-instructions.md (md5 7f03d8d2 x3); tests/test_adr_governance.py 17 passed. AC2: firmware-coding.md 4MB line now app0 0x100000 2368K, LittleFS 0x350000 640K, matching partitions_otgw_esp32.csv (app0 size 0x250000). Also AGENTS.md:64/220 and firmware-coding.md:141 reworded. debugStuff.h:25-26 comment left out: it is under src/ and would need a prerelease bump. Facts from code: platformio.ini:174/272/303 ARDUINO_USB_CDC_ON_BOOT=1 (tlsdyn and trim extend combo), OTGWSerial.cpp:880-889 HardwareSerial(0), no Serial.print/write in src/OTGW-firmware.
<!-- SECTION:FINAL_SUMMARY:END -->
