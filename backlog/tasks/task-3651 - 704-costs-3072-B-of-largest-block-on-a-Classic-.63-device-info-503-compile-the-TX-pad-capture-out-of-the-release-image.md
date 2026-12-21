---
id: TASK-3651
title: >-
  704 costs 3072 B of largest block on a Classic: .63 device/info 503; compile
  the TX pad capture out of the release image
status: To Do
assignee: []
created_date: '2026-12-21T17:58:24Z'
labels:
  - bug
  - memory
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3637000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3522. Bench .63 (Classic, ESP32-S3FH4R2, PSRAM): device/info answers 503 low heap on beta.704 in every poll and after a reboot; maxblock 7668 against the handler floor DEVICE_INFO_MIN_HEAP_BLOCK 8192 (restAPI.ino:3588, :3654); on beta.702 maxblock 10740 and 16372. Between 702 and 704 only the TASK-3522 commits landed. nm 698 -> 704: .iram0.text +1496 (of which about 1165 B is the RMT RX driver ISR code pulled in by the prerelease pad capture), .dram0.bss +936. Coordinator decision 2026-12-21 18:5x: fix A only, the pad capture behind its own build flag, on only for an explicit bench build; timing stats, the RMT transmitter and the 8192 floor stay.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Size gate on the .elf: .iram0.text + .dram0.bss + .dram0.data of the default esp32-combo image does not exceed the recorded baseline; red on the 704 elf, green on the fix
- [ ] #2 nm check: the default image has no pad capture symbols (otdPadSym, otdPadRxDone, rmt_isr_handle_rx_done); a build with the bench flag has them
- [ ] #3 Bench .63 by the bench-tester: two reboots, device/info 200 and maxblock >= 8192 both times; actual maxblock and margin reported
- [ ] #4 OTGW32 bench: tx.master.rmt true and the RMT TX counters as on 704; the notes say which 704 evidence (pad capture) does not carry over
<!-- AC:END -->
