---
id: TASK-3686
title: >-
  OpenTherm interrupt code that gains nothing from IRAM moves to flash (RMT done
  callback and the receive path, about 485 B internal RAM)
status: To Do
assignee: []
created_date: '2026-12-22T00:09:00Z'
updated_date: '2026-12-30T15:05:00Z'
labels:
  - opentherm
  - memory
milestone: m-4
dependencies:
  - TASK-3375
priority: low
ordinal: 3673000
field_updated_at:
  content: '2026-12-29T20:11:18.809Z'
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On the ESP32-S3 IRAM and the internal heap share the same SRAM, so interrupt code in IRAM costs heap. MEASURED (cloud build of origin/dev d7b640337, beta.706, esp32-combo, xtensa-esp32s3-elf-nm -S): .iram0.text 100851 B, of which 1055 B is our own OpenTherm and pulse counter code. Candidates: RMT end of frame, OpenTherm::onRmtTxDone 80 B and handBackPad 30 B; receive path, handleInterrupt 268 B, isReady 51 B, handleInterruptHelper 14 B, masterISR and slaveISR 16 B each. Total 475 B, about 485 B with alignment (estimate). REASON (from code and sdkconfig, not benched): CONFIG_RMT_TX_ISR_CACHE_SAFE is off and the GPIO ISR service is installed with ARDUINO_ISR_FLAG 0 (platform_esp32.h:1379), so these interrupts are held off during a flash write whether or not their code is in IRAM; IRAM only saves instruction cache misses. The receive path already calls digitalRead() and micros(), both in flash. Stays in IRAM: onTxTimer, setActiveState and setIdleState (315 B), the GPTimer transmitter for DIYLESS boards and the fallback. Not judged here: IRQcounter (s0PulseCount.ino, 85 B). Out of scope: the RMT TX driver (about 2.1 KB in IRAM), placed there by the prebuilt libraries and already linked for the status pixel. This does NOT fix the 7668 B largest block on the Classic: that is TASK-3375 with TASK-3329. Order proposed to Robert and accepted (2026-12-22 00:09 UTC, interactive): first the heap split, then this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A superseding or amending ADR for ADR-355 is accepted by Robert before the code changes: ADR-355 Must 3 requires the RMT done callback to be IRAM resident
- [ ] #2 nm on the esp32-combo ELF shows the moved functions at 0x42xxxxxx and onTxTimer, setActiveState and setIdleState still at 0x403xxxxx; .iram0.text before and after recorded, scripts/static_ram_baseline.json lowered in the same change
- [ ] #3 tests/test_otd_tx_isr_iram_3620.py stays green and a source gate pins which OpenTherm functions are in IRAM (red on the old source, green on the new)
- [ ] #4 Bench OTGW32, before and after, 3 runs each: RMT counters all 0, valid boiler and thermostat frames, no more receive errors than the run-to-run spread, including a run with flash writes
- [ ] #5 Bench of the GPTimer path (DIYLESS or RMT not used): lateness histogram not worse than the run-to-run spread
- [ ] #6 Library change pushed only after Robert's separate yes for that push; firmware pointer moved in its own library pointer commit
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
RMT driver rules to keep in this change, read in the ESP-IDF v5.5 guide for the ESP32-S3 (docs.espressif.com/projects/esp-idf/en/release-v5.5/esp32s3/api-reference/peripherals/rmt.html, read 2026-12-22; the link Robert gave points to 'stable', which is v6.1.1, and we build with 5.5.1). (1) Cache Safe: 'By default, the RMT interrupt is deferred when the Cache is disabled'; the option CONFIG_RMT_TX_ISR_CACHE_SAFE would also need the encoder functions in IRAM. (2) Thread Safety: functions that take an rmt_channel_handle_t 'are not thread-safe', only rmt_receive() is listed for ISR use: all RMT sends must stay in one task, which matters for ADR-354 (own OT task). Not traced: that every current sender runs in the loop task. (3) rmt_transmit() 'sends it to a job queue, which is dispatched in the ISR', so a frame can start late; the edges inside it are placed by hardware.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-23, otgw-heap: moved from milestone 2.1.0 to 2.0.0. Robert, interactive 14:12, relayed by the coordinator: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3". Lands after TASK-3743, whose block needs a fixed place in IRAM (ADR-373).

2026-12-26 otgw-docs: moved from milestone 2.0.0 to 2.0.1, with the fixed list for RC3. Robert, interactive in the BlueFlame session, 2026-12-26 between 09:32 and 09:51, passed on by the coordinator: "Akkoord met de lijst". This replaces the choice of 2026-12-24 to build the memory tasks before the stable 2.0.0.

2026-12-29 otgw-docs: moved out of 2.0.1 to 2.0.2 (moved out of 2.0.1 to keep it a minor, Robert 2026-12-29). Not quick per otgw-dev-4 (needs spec/ADR or memory bench); moved to keep 2.0.1 a minor.

2026-12-30 15:54 Robert accepted ADR-432 interactively (his words: 'Accepteren'): OpenTherm interrupt code that gains nothing from IRAM moves to flash (about 485 B); the GPTimer transmitter stays in IRAM. Work: implement (move the functions to flash, nm check, static_ram_baseline lower) and bench per AC4/AC5; milestone stays 2.0.2 (m-4).

2026-12-30 15:57 correction: ADR-432 is still Proposed. The architect sets it to Accepted only after a line from Robert himself (DM or his session); Robert was asked to send 'ADR-432 Accepted' in the DM. Until then the implementation of TASK-3686 does not start; AC1 is not ticked yet.

2026-12-30 16:03: ADR-432 is now Accepted (landed d974c87f2); the implementation of TASK-3686 may start per the earlier note.
<!-- SECTION:NOTES:END -->
