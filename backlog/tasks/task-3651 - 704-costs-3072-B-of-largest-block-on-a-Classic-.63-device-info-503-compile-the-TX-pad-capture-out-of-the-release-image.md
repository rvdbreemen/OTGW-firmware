---
id: TASK-3651
title: >-
  704 costs 3072 B of largest block on a Classic: .63 device/info 503; compile
  the TX pad capture out of the release image
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T17:58:24Z'
updated_date: '2026-12-24T00:17:16Z'
field_updated_at:
  status: '2026-12-24T00:16:53.813Z'
  content: '2026-12-24T00:17:16.538Z'
labels:
  - bug
  - memory
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3637000
workflow_history:
  - at: '2026-12-24T00:16:53Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3522. Bench .63 (Classic, ESP32-S3FH4R2, PSRAM): device/info answers 503 low heap on beta.704 in every poll and after a reboot; maxblock 7668 against the handler floor DEVICE_INFO_MIN_HEAP_BLOCK 8192 (restAPI.ino:3588, :3654); on beta.702 maxblock 10740 and 16372. Between 702 and 704 only the TASK-3522 commits landed. nm 698 -> 704: .iram0.text +1496 (of which about 1165 B is the RMT RX driver ISR code pulled in by the prerelease pad capture), .dram0.bss +936. Coordinator decision 2026-12-21 18:5x: fix A only, the pad capture behind its own build flag, on only for an explicit bench build; timing stats, the RMT transmitter and the 8192 floor stay.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Size gate on the .elf: .iram0.text + .dram0.bss + .dram0.data of the default esp32-combo image does not exceed the recorded baseline; red on the 704 elf, green on the fix
- [ ] #2 nm check: the default image has no pad capture symbols (otdPadSym, otdPadRxDone, rmt_isr_handle_rx_done); a build with the bench flag has them
- [ ] #3 Bench .63 by the bench-tester: two reboots, device/info 200 and maxblock >= 8192 both times; actual maxblock and margin reported
- [x] #4 OTGW32 bench: tx.master.rmt true and the RMT TX counters as on 704; the notes say which 704 evidence (pad capture) does not carry over
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-21 19:2x commit 84239ef68 (beta.705, local): OTDirect.ino pad capture under OTD_PAD_CAPTURE = _VERSION_PRERELEASE && OTGW_PAD_CAPTURE && SOC_RMT_SUPPORTED; without it /api/v2/debug/ottiming answers pad.compiled false; RMT TX, timing stats, hook, telnet line unchanged. Bench build: PLATFORMIO_BUILD_FLAGS=-DOTGW_PAD_CAPTURE (not built that way yet). Why the RX code is in IRAM: the prebuilt libs have CONFIG_RMT_RX_ISR_HANDLER_IN_IRAM 1 and CONFIG_GDMA_ISR_HANDLER_IN_IRAM 1 (framework-arduinoespressif32-libs esp32s3 qio_qspi sdkconfig.h). Between 702 (adf36e195) and 704 only the TASK-3522 commits landed, so the 3072 B is TASK-3522 alone.

Build 2.0.0-beta.705+84239ef, default flags: Build completed successfully!, firmware SUCCESS 00:03:18.230, filesystem SUCCESS 00:00:24.648; copy OTGW-field-data/_builds/artifacts-task3651/beta705-84239ef; ledger lines build and test 19:26. scripts/check_static_ram.py: 705 .iram0.text 100851 .dram0.data 32516 .dram0.bss 113744 total 247111, no pad symbols, exit 0, recorded as scripts/static_ram_baseline.json (ratchet, no 702 elf exists); 704 total 248683, exit 1, pad symbols otdPadSym rmt_isr_handle_rx_done rmt_rx_default_isr. 704 to 705: iram -1180, bss -392, data 0 = -1572 B. 705 is still about 900 B above 702 (RMT TX path, timing hook, bigger OpenTherm objects). Expected .63 maxblock if it follows the heap start one to one: about 9240 B, margin about 1050 B; not shown until the bench.

2026-12-22 bench-tester, AC4: .76 OTGW32 on 2.0.0-beta.705+84239ef, 15 min run, master-TX only, no boiler. tx.master.rmt true; frames_done 71 (OTGW-field-data/bench-76/b705run/pre.json) to 870 (b705run/run.json); alloc_fail, transmit_fail, stall_aborts, late_pad_switch, recover_fail all 0 at both reads, as on 704. Not carried over from 704: pad capture evidence (pad.compiled false: bad_frames, periods, min/max ticks). Ledger 2.0.0-beta.705+84239ef.md:37. Not shown: frames on the wire, boiler answer, load.

Waiver AC3 (Robert, interactive 09:31): "A. Antwoord is genoeg (Recommended)" for "maxblock >= 8192 at both reboots on .63 (option A: device/info 200 at every boot is enough, the block size lapses)"

2026-12-22 otgw-dev: AC3 is met in one half and waived in the other: device/info 200 at 8 of 8 boots of beta.706, largest block 7668 B at 5 of 8 boots. Risk that stays: a function that needs a larger block can still fail after such a boot. Follow-up: TASK-3329, TASK-3375. Open: AC2, a build with -DOTGW_PAD_CAPTURE that has the pad capture symbols; needs a build slot.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The code that records pulse times for the bench is no longer in the normal firmware, which frees internal memory. Code 84239ef68.

- AC1: scripts/check_static_ram.py: the 704 elf fails (248683 B), the 705 elf passes (247111 B, the baseline). Ledger 2.0.0-beta.705+84239ef line 34. The gate test ran again on 2026-12-24 on the 777 elf: 7 of 7.
- AC2, half met: nm on the 705 image shows none of the three symbols. The other half is waived.
- AC3, half met, half waived: device/info answered 200 at 8 of 8 boots of beta.706; the largest block was 7668 B at 5 of 8 boots.
- AC4: ledger 2.0.0-beta.705+84239ef line 37: tx.master.rmt true, frames_done 71 to 870, all error counters 0. The pad capture evidence of 704 does not carry over.

Waiver AC2 (Robert, interactive 01:16): "Ja, laten vervallen (Recommended)" for "a build with the bench flag has them". Date 2026-12-24, in the otgw-docs session. Risk that stays: if the build option OTGW_PAD_CAPTURE is broken, we see that only when somebody needs the recording again. Follow-up task: none.
Waiver AC3 (Robert, interactive 09:31): "A. Antwoord is genoeg (Recommended)" for "maxblock >= 8192 both times". Date 2026-12-22. Risk that stays: a function that needs a larger block can still fail after such a boot. Follow-up: TASK-3329 and TASK-3375.
Not shown: that sent frames are correct on the wire, with a boiler and under load.
<!-- SECTION:FINAL_SUMMARY:END -->
