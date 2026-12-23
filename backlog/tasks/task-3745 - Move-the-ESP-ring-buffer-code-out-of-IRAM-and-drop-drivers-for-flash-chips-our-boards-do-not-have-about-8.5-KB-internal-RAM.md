---
id: TASK-3745
title: >-
  Move the ESP ring buffer code out of IRAM and drop drivers for flash chips our
  boards do not have, about 8.5 KB internal RAM
status: To Do
assignee: []
created_date: '2026-12-23T12:54:33Z'
updated_date: '2026-12-23T13:40:48Z'
labels:
  - heap
  - build
milestone: 2.0.0
dependencies: []
ordinal: 3704000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 5. All boards. (a) ringbuf.c: 4202 B of IRAM to flash. (b) Octal flash and external SPI flash drivers: about 4.3 KB (4208 to 4550 B). Project copies of IDF files on the pattern of ADR-225. (b) means that modules with octal flash are not supported: check TASK-3528 first. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. Not before RC2 is out. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 An ADR (new, or an extension of ADR-225) is accepted by Robert before the push
- [ ] #2 A gate goes red when the IDF version changes or when a ring buffer user runs with the flash cache off
- [ ] #3 Bench: boot, OTA and LittleFS writes on every supported board type
- [ ] #4 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, interactive 2026-12-23 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". This replaces "De rest na RC2" of 13:49 for memory.
<!-- SECTION:NOTES:END -->
