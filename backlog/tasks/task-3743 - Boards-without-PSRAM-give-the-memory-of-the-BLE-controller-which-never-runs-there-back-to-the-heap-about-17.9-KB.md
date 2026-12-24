---
id: TASK-3743
title: >-
  Boards without PSRAM: give the memory of the BLE controller, which never runs
  there, back to the heap, about 17.9 KB
status: To Do
assignee: []
created_date: '2026-12-23T12:52:56Z'
updated_date: '2026-12-24T08:21:08Z'
field_updated_at:
  content: '2026-12-24T08:21:08.096Z'
labels:
  - heap
  - ble
  - otgw32
  - rc2-blocker
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3702000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 3. OTGW32 without PSRAM only. (a) libbtdm_app has 16977 B of code in IRAM; about 16.3 KB net can be added to the heap at boot when there is no PSRAM. Needs a project-owned linker script with start and end symbols. (b) Override the weak btInUse(), so that Arduino releases the BLE data and ROM memory: about 1.6 KB in two small regions. BLE is refused on these boards (ADR-257), which becomes a precondition. Do (b) first, it is small. Idle free heap there is about 46 KB today. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. After RC1, to be finished before RC2. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A new ADR for the linker script and the memory release is accepted by Robert before the push
- [ ] #2 A build gate goes red when code outside the BLE libraries is placed in, or calls into, the released range
- [ ] #3 The release runs only when PSRAM is absent; BLE on a PSRAM board works as before (bench)
- [ ] #4 Bench OTGW32: free heap and largest free block before and after, 3 boots per arm, plus a run of at most 60 minutes with WiFi, web UI and MQTT without a restart
- [ ] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Text for the linker script ADR (number 373, Proposed) is written and reviewed by otgw-architect on 2026-12-23. The 1.6 KB of part (b) stays unsure until the bench shows it. Do this before TASK-3686: the BLE block starts only 1564 B above 0x40378000, below which memory can never become heap.

ADR-373 accepted by Robert on 2026-12-23: interactive, 15:04, in the coordinator session ("3. ja") and interactive, 15:05, in the otgw-heap session. The gain is calculated; the bench decides. The ring buffer code is not in it and gets its own ADR with TASK-3745. Work starts after the TASK-3741 parts.

2026-12-24, beta.828 (otgw-heap), on top of beta.823. A board without PSRAM gives the BLE controller memory back to the heap at the start of setup(), as ADR-373 decides. About 16.3 KB on the OTGW32 is calculated, not measured. The build gate and its red cases are in tests/test_ble_iram_3743.py. Still open: the build itself, the size of the image, the rest of the host tests, and the bench on an OTGW32 and on a board with PSRAM.
<!-- SECTION:NOTES:END -->
