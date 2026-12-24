---
id: TASK-3743
title: >-
  Boards without PSRAM: give the memory of the BLE controller, which never runs
  there, back to the heap, about 17.9 KB
status: In Progress
assignee:
  - '@otgw-heap'
created_date: '2026-12-23T12:52:56Z'
updated_date: '2026-12-24T12:56:52Z'
field_updated_at:
  content: '2026-12-24T12:56:52.276Z'
  status: '2026-12-24T12:56:52.276Z'
  assignee: '2026-12-24T12:56:52.276Z'
labels:
  - heap
  - ble
  - otgw32
  - rc2-blocker
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3702000
workflow_history:
  - at: '2026-12-24T12:56:52Z'
    from: To Do
    status: In Progress
    checked: {ac: [2, 3, 5]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
RAM 3. OTGW32 without PSRAM only. (a) libbtdm_app has 16977 B of code in IRAM; about 16.3 KB net can be added to the heap at boot when there is no PSRAM. Needs a project-owned linker script with start and end symbols. (b) Override the weak btInUse(), so that Arduino releases the BLE data and ROM memory: about 1.6 KB in two small regions. BLE is refused on these boards (ADR-257), which becomes a precondition. Do (b) first, it is small. Idle free heap there is about 46 KB today. Source: memory and flash audit of build 767 (6b7404298), report OTGW-field-data/_builds/audit-767/audit-767-verdicts.txt (local). Figures are computed from the ELF and the linker map; nothing was built. After RC1, to be finished before RC2. Robert, typed 2026-12-23 13:49: "Alle verbeteringen als taken opvoeren in de backlogs. Ram 1, 2 en 3 na Rc1 uitvoeren en voor RC2. De rest na RC2."
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A new ADR for the linker script and the memory release is accepted by Robert before the push
- [x] #2 A build gate goes red when code outside the BLE libraries is placed in, or calls into, the released range
- [x] #3 The release runs only when PSRAM is absent; BLE on a PSRAM board works as before (bench)
- [ ] #4 Bench OTGW32: free heap and largest free block before and after, 3 boots per arm, plus a run of at most 60 minutes with WiFi, web UI and MQTT without a restart
- [x] #5 python evaluate.py --quick shows no new FAIL and the affected host tests pass
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Text for the linker script ADR (number 373, Proposed) is written and reviewed by otgw-architect on 2026-12-23. The 1.6 KB of part (b) stays unsure until the bench shows it. Do this before TASK-3686: the BLE block starts only 1564 B above 0x40378000, below which memory can never become heap.

ADR-373 accepted by Robert on 2026-12-23: interactive, 15:04, in the coordinator session ("3. ja") and interactive, 15:05, in the otgw-heap session. The gain is calculated; the bench decides. The ring buffer code is not in it and gets its own ADR with TASK-3745. Work starts after the TASK-3741 parts.

2026-12-24, beta.828 (otgw-heap), on top of beta.823. A board without PSRAM gives the BLE controller memory back to the heap at the start of setup(), as ADR-373 decides. About 16.3 KB on the OTGW32 is calculated, not measured. The build gate and its red cases are in tests/test_ble_iram_3743.py. Still open: the build itself, the size of the image, the rest of the host tests, and the bench on an OTGW32 and on a board with PSRAM.

2026-12-24 otgw-docs, commit 720553bd5 (beta.828), in RC2. AC2: scripts/check_ble_iram.py runs in the build and was OK for beta.835 (11:32); tests/test_ble_iram_3743.py, 18 OK on eab86695c, makes it red on images with other code inside the range and with a call from another library.

AC3: ledger 2.0.0-beta.835+eab8669. Classic with PSRAM: nothing released (heap.ble_released 0, err 262, 11:58) and the same three Bluetooth sensors as before (11:40). OTGW32 without PSRAM: 17096 B released.

AC5: evaluate.py --quick on 6feaa496c, 2026-12-24 13:52: 111 passed, 0 failed, 1 warning (the SAT reference is not checked out in that tree); src, platformio.ini, build.py and evaluate.py are the same there as in eab86695c (RC2). Log: OTGW-field-data/_comms/evidence-20261224/evaluate_quick_6feaa496c.log. test_ble_iram_3743.py is green on eab86695c.

AC4 stays open. OTGW32, free heap after a start: beta.823 66872, 66868 and 66864 B, beta.835 96976 and 96976 B; the third start of beta.835 was read by hand and does not count (The Boss, 13:45). The difference is of all changes between 823 and 835 together. The run of 15 minutes with the web page and MQTT had no restart (12:55). The extra start follows this afternoon.
<!-- SECTION:NOTES:END -->
