---
id: TASK-3742
title: >-
  Clean up unused and double static buffers outside SAT, about 5.5 KB internal
  RAM
status: To Do
assignee: []
created_date: '2026-12-23T12:52:15Z'
updated_date: '2026-12-23T13:39:19Z'
labels:
  - heap
  - firmware
  - rc2-blocker
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3701000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 2. All boards. (a) tzProcessor (OTGW-firmware.h:1237) is never used and the AceTime zone cache can go from 3 to 2 slots, not 1: 1176 B. (b) s_dlFlushBuf, the second Dallas label buffer: 2049 B; keep the TASK-1912 behaviour that a POST during the flash write is accepted, with a chunked write or a temporary buffer; name ADR-053 in the choice. (c) TelnetStream is linked and never used: 700 B; also in platformio.ini, build.py and the About text with its language packs. (d) NimBLE ATT prepare-write pool from 64 entries to 1: 756 B; the ADR-185 text only allows CONFIG_BT_NIMBLE macros and must be amended. (e) otSchedule: reorder the fields and use a 16 bit interval, 20 to 12 bytes per entry: 840 B. Sum 5521 B. Each part is its own commit. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. After RC1, to be finished before RC2. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 tests/test_dallas_labels_ram_copy.py stays green, including the POST during the flash write, and a failed allocation loses no labels
- [ ] #2 The ADR-185 amendment is accepted by Robert before part (d) is pushed
- [ ] #3 A BLE scan on a PSRAM board still finds the sensors
- [ ] #4 Schedule intervals and values are identical before and after for every otSchedule entry (host test)
- [ ] #5 check_static_ram.py before and after on the same commit base is recorded and the baseline is lowered in the same change
- [ ] #6 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
otSchedule: every writer runs on the loop task or in setup() (checked with scripts/graph.py and grep at 28c0929c6: addCommandToQueue() and sendPICSerial() queue a command from another task, OTGW-Core.ino:4083 and :4637), so bit fields are safe and the part saves 1365 B. The comment at OTDirect.ino:836 that names the async_tcp task dates from before TASK-1761.

Added to this task: the second SAT marker buffer (2561 B, boards without PSRAM), in one change with the Dallas buffer. NimBLE pools: try -D MYNEWT_VAL_* build flags first (936 B); only when that does not work is a change of ADR-185 needed.
<!-- SECTION:NOTES:END -->
