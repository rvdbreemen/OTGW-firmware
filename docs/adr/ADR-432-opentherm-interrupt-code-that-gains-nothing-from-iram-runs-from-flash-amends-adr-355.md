---
id: "ADR-432"
title: "OpenTherm interrupt code that gains nothing from IRAM runs from flash (amends ADR-355)"
status: "Accepted"
date: "2026-12-30"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-355"
topics:
  - "internal memory"
  - "opentherm"
  - "interrupts"
  - "flash cache"
aliases:
  - "TASK-3686"
  - "IRAM residency of the RMT done callback"
components:
  - "OpenTherm library fork"
  - "OT-Direct receive path"
symbols:
  - "onRmtTxDone"
  - "handBackPad"
  - "handleInterrupt"
  - "isReady"
  - "masterISR"
  - "slaveISR"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-432 OpenTherm interrupt code that gains nothing from IRAM runs from flash (amends ADR-355)

## Status

Accepted, 2026-12-30.

## Status History

```yaml
status_history:
  - date: 2026-12-30
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-30
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, private message on Discord 1587847762542854175: \"ADR-432 Accepted\""
    changed_via: adr-kit lifecycle
```

## Context

Terms: IRAM (instruction memory: the internal memory that holds program code), RAM (random access memory), ISR (interrupt service routine), RMT (remote control transceiver, the ESP32 peripheral that plays a frame by itself), GPIO (general purpose input and output pin), GPTimer (general purpose timer), OT (OpenTherm), SDK (software development kit).

On the ESP32-S3 the code in IRAM and the internal heap use the same memory. Every byte of code that we place in IRAM is a byte less for the heap. Code normally goes in IRAM for one of two reasons: it must run while the flash is being written, or it must not wait for the flash cache.

ADR-355, Must point 3, asks for the first kind: "The done callback is IRAM resident and calls only interrupt-safe, IRAM resident functions". That does not give what it was meant for:

- **The interrupts wait during a flash write anyway.** In the SDK configuration that we build with (arduino-esp32 3.3.5, `esp32s3/sdkconfig`) `CONFIG_RMT_TX_ISR_CACHE_SAFE` and `CONFIG_ARDUINO_ISR_IRAM` are both off. With the second one off, `ARDUINO_ISR_FLAG` is 0 (`esp32-hal.h:53`), and our own installation of the GPIO interrupt service uses that same flag (`platformGpioIsrServiceInstallEarly()`, `platform_esp32.h:1616`). So the RMT done interrupt and the receive interrupt are held back while the flash cache is off, wherever their code is.
- **The receive path already leaves IRAM.** `handleInterrupt()` calls `micros()`, and through `readState()` also `digitalRead()`. Both are in flash (`OpenTherm.cpp:206`, `:550-553`).
- **One function is not used by an interrupt at all.** `isReady()` is marked for IRAM, but only normal code calls it (`OpenTherm.cpp:190`, `:468`, `:503`, `:514`, and `OTDirect.ino`).

What is left is that IRAM saves a wait for the flash cache now and then. For these functions that matters little:

- The RMT done interrupt comes after the frame. The edges in the frame are made by the peripheral.
- The receive path tells a half bit (500 us) from a whole bit (1000 us) with a limit of 750 us (`OpenTherm.cpp:571`). That leaves about 250 us on both sides.

Sizes, measured with `nm -S` on the cloud build of d7b640337 (2.0.0-beta.706). The library is still at the same commit (1f283fa):

| Function | Bytes |
| --- | --- |
| `OpenTherm::handleInterrupt` | 268 |
| `OpenTherm::onRmtTxDone` | 80 |
| `OpenTherm::isReady` | 51 |
| `OpenTherm::handBackPad` | 30 |
| `masterISR`, `slaveISR` | 16 each |
| `OpenTherm::handleInterruptHelper` | 14 |
| Total | 475, about 485 with alignment (estimate) |

For scale: all code in IRAM was 92868 bytes in 2.0.0-beta.1044 (`scripts/static_ram_baseline.json`). So this is about 0.5 % of it.

Code references are at origin/dev 3f6dcf95f, those to `OpenTherm.cpp` at library commit 1f283fa.

## Decision

The end-of-frame code of the RMT transmitter and the receive code of our OpenTherm library run from flash, as long as the interrupts that call them are held back during a flash write anyway.

**Decision Maker:** Robert van den Breemen, 2026-12-30, "ADR-432 Accepted" (Discord message 1587847762542854175), on a proposal by Agent: Claude (otgw-architect), based on TASK-3686.

1. **To flash:** `onRmtTxDone()`, `handBackPad()`, `handleInterrupt()`, `handleInterruptHelper()`, `readState()` and `isReady()` in the library, and `masterISR()` and `slaveISR()` in `OTDirect.ino`. `readState()` goes along because `handleInterrupt()` is its only caller.
2. **Stays in IRAM:** `onTxTimer()`, `setActiveState()` and `setIdleState()` (315 bytes). They make every edge on boards without the RMT transmitter and when the RMT channel cannot be had. A late edge there is a wrong edge (TASK-3620).
3. **What changes in ADR-355.** Only the demand in Must point 3 that the done callback, and what it calls, is in IRAM. The rest of that point stays: only functions that are safe in an interrupt, the time from `esp_timer_get_time()`, no logging, no allocation.
4. **Condition.** When a later SDK configuration switches on `CONFIG_RMT_TX_ISR_CACHE_SAFE` or `CONFIG_ARDUINO_ISR_IRAM`, the code for that interrupt goes back to IRAM first. An interrupt that does run during a flash write must not call code in flash: that is a crash.

## Decision Contract

### Must

- Keep `onTxTimer()`, `setActiveState()` and `setIdleState()` in IRAM.
- Keep the done callback free of logging, allocation and functions that are not safe in an interrupt.
- Check in a test that both SDK options are off, and that only the three functions of point 2 are marked for IRAM in the library.
- Measure this change apart, against the same build without it.

### Must Not

- Change what the functions do.
- Move the code before this decision is accepted.
- Push the library without a separate yes from Robert for that push.

### Exceptions

- The timing measurement `OTDTimingAccess::txIsr` and the pad capture `otdPadRxDone` (`OTDirect.ino:103`, `:241`), and the pulse counter `IRQcounter` (`s0PulseCount.ino:24`) are not judged here and stay as they are.
- The interrupt code of the RMT driver itself (about 2.1 KB) comes from the prebuilt libraries and is not part of this.

### Verification

Guideline-level (ADR-080): no gate yet. The test below becomes the gate. TASK-3686 holds the criteria:

- A source test, red on the old code and green on the new, for the functions in IRAM and the two SDK options. `tests/test_otd_tx_isr_iram_3620.py` stays green.
- `nm` on the build: the moved functions at 0x42xxxxxx, the three of point 2 at 0x403xxxxx. The size of `.iram0.text` before and after, and a lower number in `scripts/static_ram_baseline.json`.
- OTGW32, three runs before and three after, one of them with flash writes: the RMT error counters stay 0, and there are no more receive errors than the difference between runs.
- The timer transmitter (RMT not used): the edges are not later than the difference between runs.
- The answer time of `device/info` and `sat/status`, before and after. This was not measured apart for ADR-424.

## Alternatives Considered

- **Leave everything in IRAM.** No work and no risk. The gain is small, so this is a fair choice. The cost is about 485 bytes of internal memory for a protection that does not work.
- **Move only the RMT end of frame.** That is 110 bytes, and it needs the same change of ADR-355. The receive path is the larger part and already depends on the flash.
- **Make the interrupts really run during a flash write.** That needs `CONFIG_RMT_TX_ISR_CACHE_SAFE`, so SDK libraries built by ourselves, and more code in IRAM. ADR-355 forbids a custom SDK configuration, and it costs memory where this decision wants to save it.
- **Move the timer transmitter too.** It would give 315 bytes more, but it makes every edge from an interrupt. TASK-3620 moved it to IRAM for that reason.

## Consequences

**Positive:**

- About 485 bytes more internal heap on every board (estimate; TASK-3686 measures it).
- The rule for what goes in IRAM matches what the hardware does.

**Negative:**

- An interrupt can now wait for the flash cache at its start. How long is not measured. The receive path has about 250 us of room.
- It does not solve the largest free block of 7668 bytes on the Original OTGW. That is TASK-3375 with TASK-3329.
- The library moves further from the original one.

**Risks and mitigations**

- *Risk:* it gets slower. ADR-424 and ADR-426 also moved code to flash and were withdrawn after a build with them was 21 % slower on `device/info`; their own share in that was not measured. *Mitigation:* those moved code that everything uses, and this moves code for OpenTherm frames only. It is measured apart before it lands.
- *Risk:* a new SDK version switches one of the options on, and the firmware crashes during a flash write. *Mitigation:* the test on both options.

## Related Decisions

- **ADR-355**: amended, Must point 3, only the place of the code.
- **ADR-354**: the OpenTherm code in its own task. Unchanged: all sends stay in one task.
- **ADR-373**: the block of Bluetooth code in IRAM. This change lands after it.
- **ADR-424**, **ADR-426**: earlier moves to flash, both withdrawn. The reason to measure this one apart.
- **ADR-123**: the model for tasks and interrupts. Unchanged.

## References

- TASK-3686 (this change), TASK-3620 (the timer transmitter in IRAM).
- `src/libraries/OpenTherm/src/OpenTherm.cpp`, `src/OTGW-firmware/OTDirect.ino`, `src/libraries/Platform/src/platform_esp32.h`.
- ESP-IDF 5.5, RMT, section on cache safety: <https://docs.espressif.com/projects/esp-idf/en/release-v5.5/esp32s3/api-reference/peripherals/rmt.html>. Read for TASK-3686 on 2026-12-22.
