---
id: TASK-3528
title: >-
  OTGW32 with an ESP32-S3-WROOM-1 N8R8 module: board detection by module type,
  GPIO33-37 safety and one image vs a separate OPI image
status: To Do
assignee: []
created_date: '2026-12-17T23:21:25Z'
updated_date: '2026-12-17T23:22:01Z'
labels:
  - combo
  - hardware
  - otgw32
  - needs-maintainer-ok
dependencies:
  - TASK-3529
priority: high
ordinal: 1451000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-12-17 (interactive, 21:51 UTC): 'Ja er staat een otgw32 met N8P8 in de planning.' (read as N8R8, to be confirmed). The combo uses psramFound() as 'this is a LOLIN' (isOtgw32HardwarePossible, startStatusPixel, TASK-1730/TASK-1221). All S3 envs build with memory_type qio_qspi (platformio.ini:26); octal PSRAM needs an OPI build. With an OPI build an N8R8 OTGW32 would not start OT-Direct and would get WS2812 data on GPIO47 (bypass relay); octal PSRAM occupies GPIO33-37 while the combo touches 35/36 before the board is known. See ADR-357 'Planned hardware'.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Bench: boot of today's qspi esp32-combo on an N8R8 module recorded (psramFound, flash size, OT-Direct starts, no reset)
- [ ] #2 Module-type helper in the Platform library reads PSRAM mode/size and flash size independent of sdkconfig (eFuse or chip ID), with the source cited
- [ ] #3 No GPIO33-37 access before the module type is known; host test
- [ ] #4 Decision by Robert: one combo image without N8R8 PSRAM, or a separate OPI image, recorded in an ADR
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-17: renumbered from TASK-3520 (branch claude/modest-ramanujan-njefug) to TASK-3528, because dev created its own TASK-3520 while this branch was open. Commits before this one name the old id. ADR-354 (DIYLESS) is now ADR-357 for the same reason.
<!-- SECTION:NOTES:END -->
