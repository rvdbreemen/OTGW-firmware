---
id: "ADR-426"
title: "The code of malloc and free runs from flash while the firmware only scans over Bluetooth (extends ADR-373)"
status: "Deprecated"
date: "2026-12-27"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
format: "canonical"
topics: ["internal memory", "linker script", "malloc", "flash cache", "Bluetooth"]
aliases: ["heap code in flash", "CONFIG_HEAP_PLACE_FUNCTION_INTO_FLASH"]
components: ["build", "scripts/heap_flash_ld.py", "scripts/check_heap_flash.py"]
symbols: ["MORE_THAN_SCAN", "KNOWN_CALLERS", "KNOWN_OWN"]
context_scope: "selective"
---

<!-- markdownlint-disable MD025 -->

# ADR-426 The code of malloc and free runs from flash while the firmware only scans over Bluetooth (extends ADR-373)

## Status

Deprecated, 2026-12-27: withdrawn by Robert on the day it was accepted, after the measurement. It was never in a public release.

**Not in the firmware (2026-12-27, 21:28).** Robert typed in the coordinator session (2026-12-27T20:28:36Z): "Kunnen we 3906 terugdraaien want het lijkt erop dat dit slecht werkt." The change was taken out and is not in a public release; RC5 (2.0.0-beta.1043) goes out without it. Asked what to do with this decision and its task, he answered, interactive (2026-12-27T20:31:15Z): "Intrekken, taak sluiten (Recommended)". The option said that nobody tries this again without seeing the figures; they are below.

The measurement passed limit 3 of Verification, which stops the change. At 18:14 Robert first let that limit go (2026-12-27T17:14:52Z): "Accepteren en de resultaten accepteer ik. Dus dit blijft erin." That waiver no longer holds. In between, a test on an OTGW32 wrote files for 10 minutes: 96 and 102 OpenTherm messages later than 1.15 s with the change, 98 and 96 without it, in fewer uploads with it (436 and 435 against 502 and 485). So there were about 12 % fewer uploads with the change; the computer was busy with other tests, and what caused the difference was not measured. An effect of the change on the late messages was not shown and is not ruled out.

The mean time of a `malloc` or `free` became about 8 to 35 times as long.

Extra time of `malloc` and `free`, on an OTGW32 without PSRAM, in the order before, after, before, after, windows of 5 minutes:

| | At rest | Under load (15 page loads, about 370 REST calls) | Limit |
|---|---|---|---|
| Share of one core | 1.242 and 1.199 % | 5.918 and 6.006 % | 1 %, passed |
| One `malloc` plus `free` at p99 | 0.887 and 0.819 ms | 0.819 and 0.819 ms | 1 ms, not passed |
| Mean cycles of `malloc` | 2,250 to about 25,500 | 2,680 to about 21,100 | |
| Mean cycles of `free` | about 990 to 32,500 | 980 to 17,200 | |

The longest single call was a `free` of 40.7 ms, once under load; before the change the longest `free` in such a window was 3.7 and 5.5 ms. Measured with two probe builds, 2.0.0-beta.9822+bee3cd7 (before) and 2.0.0-beta.9823+cc0afbd (after), which hold the same change.

## Status History

```yaml
status_history:
  - date: 2026-12-27
    status: Proposed
    changed_by: "Agent: Claude (otgw-heap)"
    reason: Initial proposal
    changed_via: adr-kit
  - date: 2026-12-27
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert accepted it together with ADR-424, interactive in the coordinator session on 2026-12-27 at 16:15 (2026-12-27T15:15:03Z): 'Beide nu accepteren'. The question said that the gain is proven on an OTGW32, that the load trial passed on an Original OTGW (541 writes, no crash), and that three things are open: whether it gets slower, the load trial on an OTGW32, and that the safety on the OTGW32 rests on the analysis of the code for now. The advice, to measure first, was not chosen. Robert has not read the text of this ADR"
    changed_via: adr-kit lifecycle
  - date: 2026-12-27
    status: Deprecated
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive in the coordinator session on 2026-12-27 (2026-12-27T20:31:15Z): 'Intrekken, taak sluiten (Recommended)'. The measured cost was 1.2 % of one core at rest and 6.0 % under load, against a limit of 1 %. The change is not in the firmware; malloc and free run from internal memory again"
    changed_via: adr-kit lifecycle
```

## Context

`malloc` and `free` hand out and take back memory. The code behind them, the library `libheap.a`, stands in internal memory: 6,649 B in the image of beta.1017. ESP-IDF, the framework of the chip maker, puts it there for speed and for code that runs while the flash chip is written. At that moment the flash cache is off, and code in flash cannot be read.

ESP-IDF has a setting that moves this code to flash, `CONFIG_HEAP_PLACE_FUNCTION_INTO_FLASH`. Its help text calls it safe only when no function of the heap is called from an interrupt that runs while the cache is off. Our framework libraries come prebuilt with the setting off, and we do not rebuild them (ADR-225). Since ADR-373 every build links with its own generated copy of the linker script, and that copy can make the same change.

An audit of 2026-12-23 called this change not worth it, because every `malloc` gets slower when its code is not in the cache.

Robert, typed 2026-12-27 09:15 in the session of otgw-heap: "Voer voorstel 1, 2 en 3 uit. En taak 3755. Allemaal een RC5." This is proposal 3.

## Decision

The generated linker script places all code of `libheap.a` in flash, and the build refuses an image in which an interrupt that runs while the flash cache is off could reach that code by a known way.

**Decision Maker:** Robert van den Breemen asked for the work (quote above). The shape is a proposal of Agent: Claude (otgw-heap).

1. **How:** the lines of the linker script that place parts of `libheap.a` in internal memory go out, the library is left out of the general `.iram1` rule, and one rule in flash takes all of it (`scripts/heap_flash_ld.py`).
2. **`malloc` and `free` themselves stay** in internal memory: they belong to the C library and are a few lines that call the heap.
3. **The firmware only scans over Bluetooth.** It does not advertise, connect or synchronise while this decision stands.
4. **Every build is checked** on the finished image (`scripts/check_heap_flash.py`).

**Gain:** 6,656 B of internal memory on every board, measured on the builds of beta.1022 and beta.1023: the free memory starts that much lower. On an OTGW32 the free memory at rest was 6,588 B higher (median of three starts per build). The code itself is 6,624 B; the rest comes from alignment. The firmware file gets 96 B smaller. It already holds the code of internal memory, which only gets another address.

**Which interrupts run while the cache is off, and do they reach the heap?** The calls were followed in the image of beta.1017 and in the ROM of the chip, over every branch and through the tables of pointers of the drivers. This is an analysis of the code, not a measurement. On 2026-12-27 beta.1039, which holds this change and that of ADR-424, passed a load trial on an Original OTGW with S3 module (PSRAM): 541 file writes of 90,000 B with WiFi and Bluetooth scanning active, updates over WiFi, no restart and no crash log. No OpenTherm devices were connected. The same trial on an OTGW32 has not been done.

| Interrupt | Reaches the heap |
|---|---|
| WiFi (`wDev_ProcessFiq`, `pp_post`) | no |
| Bluetooth, scanning, passive and active | no. For the calls that the analysis could not name, every function at that place in any driver table was followed too. Only one of those uses the heap, `r_ble_util_buf_env_deinit`, and the code at that place (`r_lld_scan_process_pkt_rx_adv_rep`) reads another table, where the function is `r_ke_msg_send` |
| Bluetooth, advertising | **yes**: `r_lld_adv_frm_isr` → `r_lld_adv_adv_data_set` → `r_ble_util_buf_adv_tx_free` → `r_emi_free_em_mapping_by_offset` → `free`. Periodic advertising and the test mode end in the same function |
| Bluetooth, making a connection, a connection, and periodic synchronisation | not cleared: no proven way, but not every call was named. This firmware does not use them, so they are forbidden |
| Tick and its hook, timers, the call from the other core, the clock | no. The script reports `tlsf_memalign_offs` under `esp_ipc_isr_handler`. That is a reading error of the disassembler: it reads two filler bytes after a jump (`40376b62`) as code. Read from the jump target `40376b64`, the bytes are `l32r`, `movi.n`, `s32i.n`, the same as in the branch for the other core. `timer_alarm_isr` calls `timer_alarm_handler`, set in `esp_timer_init`, and that only sends a `FromISR` message. `esp_vApplicationTickHook` calls the registered functions; the image registers two, `tick_hook` (the watchdog) and `usb_serial_jtag_sof_tick_hook` (the USB port), and neither uses the heap |

**Functions in internal memory that call `free` themselves.** All callers of the heap in internal memory were listed from the image of beta.1025. One of them is meant for interrupts: `esp_event_isr_post_to`. Its `free` never runs. The function clears the event first, and an event posted from an interrupt never gets allocated data (`esp_event.c:429-438` and `998-1019`, with `CONFIG_ESP_EVENT_POST_FROM_ISR` on). The machine code reads that flag and jumps over the call. The check script does not see such a caller, because `free` itself stays in internal memory; the fixed version of the libraries guards it.

**The task that writes the flash** asks for no memory while the cache is off. A write uses a small buffer on the stack. A read takes its buffer before the cache goes off and gives it back after the cache is on again (`esp_flash_api.c:908-952`). No other task runs in between, because the scheduler is stopped on both cores.

Our own interrupts are off during a flash write: no source file asks for `ESP_INTR_FLAG_IRAM` (checked by ADR-392).

## Decision Contract

### Must

- Stop the build when `libheap.a`, `sections.ld` or the ESP-IDF version is another one, and follow the interrupts again before the new value goes in.
- Check the finished image on every build: heap code in flash, no unknown owner of a heap address in internal memory, no Bluetooth function for advertising, a connection or periodic synchronisation, no unknown function of our own in internal memory.
- Lower the recorded value of `scripts/check_static_ram.py` in the same change.

### Must Not

- Advertise, connect or synchronise over Bluetooth, or switch on the peripheral or broadcaster role, while this decision stands.
- Ask for or free memory in an interrupt.
- Change files of the shared framework packages.

### Exceptions

- The update program (safeboot) is a project of its own and keeps the script of the framework.

### Verification

- `tests/test_heap_flash_3906.py`: a stop on other framework files, each rule red once, and the real linker red without the change and green with it.
- Speed on an OTGW32, in the order before, after, before, after. The two runs of "before" give the noise. Each of these stops the change:
  1. the median or p95 of REST or of the web page is more than 10 % slower and more than three times the noise;
  2. the p99 of the OpenTherm timing (`p99_late_us`) is more than 10 µs, one step of the counter, higher in both runs, or there is a stall or a lost frame that "before" does not have; `max_late_us` is reported for each run as well, because `malloc` and `free` hold a lock with the interrupts off, and a cache miss makes that longer;
  3. the extra time of `malloc` and `free`, times the measured calls per second, is more than 1 % of one core, or one pair takes more than 1 ms at p99.
- Bench on an Original OTGW with S3 module (Bluetooth on) and on an OTGW32: updates over WiFi and file writes under load, no restart and no crash log.

## Alternatives Considered

- **A. Move only the part that hands out memory, and keep `free` in internal memory.** Then advertising would stay possible. Rejected: both use the same functions (`tlsf`, the lock, the check of the block), so most of the gain is lost.
- **B. Rebuild the framework with the setting.** The same result. Rejected for the reasons in ADR-225.
- **C. Use the heap code in the ROM of the chip** (`CONFIG_HEAP_TLSF_USE_ROM_IMPL`). Rejected: it needs another build of the framework too, and it changes the code instead of its place.
- **D. Do nothing.** This stays the outcome when the speed or the bench test fails; the change is a commit of its own.

## Consequences

**Benefits**

- 6,656 B more free internal memory on every board.

**Trade-offs**

- `malloc` and `free` are slower when their code is not in the cache. A call takes about 8 to 35 times as long on average, and that costs about 6 % of one core under load. Robert first accepted that after the measurement and then had the change taken out (see Status). What it does to the web page, REST and the OpenTherm timing is not measured yet.
- Bluetooth advertising, a connection or periodic synchronisation needs a new decision first.

**Risks and mitigations**

- *Risk*: an interrupt asks for memory during a flash write in a way that the analysis missed. The unit then restarts with "Cache disabled but cached memory region accessed". *Mitigation*: the check on every build, the pinned libraries, and file writes on the bench with WiFi and Bluetooth active.
- *Risk*: rule 4 of the check knows names, not calls. A known function that starts to use the heap is not seen. *Mitigation*: the list says for each name that it asks for no memory, and a change of that code is reviewed.

## Related Decisions

- **ADR-373 (the generated copy of the linker script)**: this adds one more change to that copy.
- **ADR-424 (FreeRTOS functions in flash)**: the same method; this one comes after it.
- **ADR-392 (ring buffer code in flash)**: its check that no source file asks for `ESP_INTR_FLAG_IRAM` is part of the reasoning here.
- **ADR-388 (values of the Bluetooth library)**: the firmware only scans.

## References

- TASK-3906. `scripts/heap_flash_ld.py`, `scripts/check_heap_flash.py`, `tests/test_heap_flash_3906.py`.
- ESP-IDF 5.5.1: `components/heap/linker.lf`, `components/heap/Kconfig`, `components/bt/controller/esp32c3/bt.c`, `components/esp_wifi/esp32s3/esp_adapter.c`.
