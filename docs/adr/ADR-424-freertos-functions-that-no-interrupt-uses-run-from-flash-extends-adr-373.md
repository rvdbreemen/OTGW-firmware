---
id: "ADR-424"
title: "FreeRTOS functions that no interrupt uses run from flash (extends ADR-373)"
status: "Deprecated"
date: "2026-12-27"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
format: "canonical"
topics: ["internal memory", "linker script", "FreeRTOS", "flash cache"]
aliases: ["FreeRTOS in flash", "CONFIG_FREERTOS_PLACE_FUNCTIONS_INTO_FLASH"]
components: ["build", "scripts/freertos_flash_ld.py", "scripts/check_freertos_flash.py"]
symbols: ["MOVED", "KNOWN_CALLERS"]
context_scope: "selective"
---

<!-- markdownlint-disable MD025 -->

# ADR-424 FreeRTOS functions that no interrupt uses run from flash (extends ADR-373)

## Status

Deprecated, 2026-12-28: withdrawn by Robert after the speed was measured. It was never in a public release.

**Not in the firmware.** 2.0.0-beta.1043, with this change, was slower on an OTGW32 than RC4 (2.0.0-beta.1017), and one figure passed the 20 % that Robert had set as the limit for RC5. Measured in the order 1017, 1043, 1017, 1043, without errors:

| OTGW32 without PSRAM | RC4, two runs | beta.1043, two runs | Difference |
|---|---|---|---|
| `device/info`, median | 92.7 and 90.6 ms | 111.5 and 109.8 ms | +21 % |
| `device/info`, p95 | 128 and 129 ms | 157 and 155 ms | +21 % |
| `sat/status`, median | 76.8 and 79.3 ms | 87.5 and 87.3 ms | +12 % |
| Loading the web page, median | 1161 and 1142 ms | 1312 and 1283 ms | +13 % |

The OpenTherm messages were not late in any run. On an Original OTGW with PSRAM the medians were at most 8 % slower.

**What this does not show:** the share of this change. beta.1043 also holds other changes since RC4, and this change was not measured apart.

Robert, interactive in the coordinator session, chose to take the change out (2026-12-28T05:54:07Z): "Flash-stap terugdraaien". On what to do with this decision and its task he answered (2026-12-28T05:55:10Z): "Intrekken, taak sluiten". The advice, to keep both and measure this change apart after 2.0.0, was not chosen.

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
    reason: "Robert accepted it together with ADR-426, interactive in the coordinator session on 2026-12-27 at 16:15 (2026-12-27T15:15:03Z): 'Beide nu accepteren'. The question said that the gain is proven on an OTGW32, that the load trial passed on an Original OTGW (541 writes, no crash), and that three things are open: whether it gets slower, the load trial on an OTGW32, and that the safety on the OTGW32 rests on the analysis of the code for now. The advice, to measure first, was not chosen. Robert has not read the text of this ADR"
    changed_via: adr-kit lifecycle
  - date: 2026-12-28
    status: Deprecated
    changed_by: "User: Robert van den Breemen"
    reason: "Robert, interactive in the coordinator session on 2026-12-28 (2026-12-28T05:55:10Z): 'Intrekken, taak sluiten'. beta.1043 with this change answered device/info 21 % slower than RC4 on an OTGW32, against a limit of 20 %; the share of this change was not measured apart. The change is not in the firmware"
    changed_via: adr-kit lifecycle
```


## Context

FreeRTOS is the small operating system under the firmware. Its code stands in internal memory (IRAM), because code there keeps running while the flash chip is written: at that moment the flash cache is off, and code in flash cannot be read. On the ESP32-S3 that room comes straight out of the memory that programs can use.

Most FreeRTOS functions never run at such a moment. While the cache is off the scheduler is stopped on both processor cores, so no task runs except the one that writes. What does run are the interrupts that are allowed then. ESP-IDF, the framework of the chip maker, therefore has a setting that moves every function that no interrupt uses to flash: `CONFIG_FREERTOS_PLACE_FUNCTIONS_INTO_FLASH`. Its help text says it "saves up to 8KB of IRAM". Our framework libraries come prebuilt with that setting off, and we do not rebuild them (ADR-225).

Since ADR-373 every build links with its own generated copy of the framework's linker script. That copy can make the same change.

Robert, typed 2026-12-27 09:15 in the session of otgw-heap: "Voer voorstel 1, 2 en 3 uit. En taak 3755. Allemaal een RC5." This is proposal 2.

## Decision

The generated linker script places the FreeRTOS functions that ESP-IDF 5.5.1 lists for `CONFIG_FREERTOS_PLACE_FUNCTIONS_INTO_FLASH` in flash; all other FreeRTOS functions stay in internal memory.

**Decision Maker:** Robert van den Breemen asked for the work (quote above). The shape is a proposal of Agent: Claude (otgw-heap).

1. **The list is that of ESP-IDF, not ours.** It is the list in `components/freertos/linker.lf` of version 5.5.1, for the settings of our framework: 164 functions. A test reads an unchanged copy of that file and compares.
2. **What stays:** the functions for interrupts (`...FromISR`), the task switch, the tick, the critical sections, and the functions that the list of ESP-IDF does not name.
3. **How:** the linker takes the first rule that fits. The two rules that put `libfreertos.a` in internal memory are replaced by the exact list of sections that stay, read from the library itself. One rule for flash takes the rest.
4. **Every build is checked** on the finished image (`scripts/check_freertos_flash.py`), and stops when a function is in the wrong place, or when new code in internal memory refers to a moved function.

**Gain:** 9,984 B of internal memory on every board, measured on the builds of beta.1021 and beta.1022: the free memory starts that much lower. On an OTGW32 the free memory at rest was 10,020 B higher (median of three starts per build). The code itself is 10,176 B; the rest is lost to alignment. The firmware file grows by 736 B. It already holds the code of internal memory, which only gets another address, but a call between internal memory and flash takes a few bytes more.

**Why it is safe while the cache is off.** Checked by reading the source of ESP-IDF 5.5.1 and by following the calls in the image of beta.1017. On 2026-12-27 beta.1039, which holds this change and that of ADR-426, passed a load trial on an Original OTGW with S3 module (PSRAM): 541 file writes of 90,000 B with WiFi and Bluetooth scanning active, updates over WiFi, no restart and no crash log. No OpenTherm devices were connected. The same trial on an OTGW32 has not been done.

The calls of the interrupts of WiFi, Bluetooth (scanning, the only role that the firmware uses), the tick, the timers, the other core and the clock were followed in that image and in the ROM: none reaches a lock of the C library, and none reaches a moved function from code in internal memory. The one path to a moved function, that of the task watchdog, already ran through code in flash before this change (`task_wdt_timeout_abort`).

The check on the first build with this change found one more caller, which the reading had missed: `lock_acquire_generic`. It was reviewed before it came on the list. The check looks at callers outside FreeRTOS only. The FreeRTOS functions that stay and use a moved one were listed from the image of beta.1025; the pinned version of the library guards that list.

| Code in internal memory that uses a moved function | Why it does not run while the cache is off |
|---|---|
| `spi_flash_disable_interrupts_caches_and_other_cpu`, `spi_flash_op_block_func`, `spi_flash_enable_interrupts_caches_and_other_cpu` | `vTaskSuspendAll()` comes before the cache goes off, `xTaskResumeAll()` after it is on again (`cache_utils.c:89-236`) |
| `spi_flash_os_yield` | waits only when the scheduler runs (`spi_flash_os_func_app.c:189-198`), and it is stopped then |
| `ipc_task` (our copy, ADR-225) | takes its work before the function that stops the core, and reports after that function has returned |
| locks of the log and of the WiFi driver | a lock is for tasks |
| locks of the C library (`lock_acquire_generic`, `lock_init_generic`, `lock_release_generic`) | no interrupt that runs while the cache is off reaches them. The branch for an interrupt uses the `FromISR` functions, but a lock that does not exist yet is made first, with a moved function, also when an interrupt asks (`locks.c:128-134`). So the reason is the calls, not that branch |
| locks of the SPI bus | taken by a task that uses an SPI driver |
| the interrupt of the WiFi driver | followed to the end through the ROM code, by two agent sessions, each with its own scripts: it reaches `pp_post`, which uses `_queue_send_from_isr` for every signal above 17 and then no moved function. For signal 14 it takes the branch for a task, through `queue_send_wrapper`. That wrapper was in flash before this change too, so a signal 14 during a flash write would already have stopped beta.1017. Whether that signal ever comes is not known |
| `prvCopyDataToQueue` (FreeRTOS, stays) | calls the moved `xTaskPriorityDisinherit` only for a mutex, and an interrupt cannot send to one (`queue.c:1219-1224`, `2462-2469`; the machine code tests the same two fields) |
| `xTaskCreatePinnedToCore`, `xTaskCreateStaticPinnedToCore`, `vTaskSetThreadLocalStoragePointerAndDelCallback`, `__getreent`, `xTaskGetCoreID`, `xEventGroupSetBitsFromISR` (FreeRTOS, stay) | the first three are for tasks. No code in internal memory calls the next two. The ROM can call `__getreent` through a table; none of the interrupts that were followed gets there, except through a failed assertion, and then the gateway is already stopping. The last one is not used, and only hands the address of a moved function to the timer task |
| the interrupts of the Bluetooth driver | followed over every branch, tables of pointers included: they reach the `FromISR` functions only. `r_vhci_flow_on` also has a call for tasks, and asks first whether it runs in an interrupt |
| `start_cpu_other_cores` | runs once, at the start of the second core, with the cache on |

## Decision Contract

### Must

- Take the list from the `linker.lf` of the ESP-IDF version in our framework, and compare it again when that version changes.
- Stop the build when `libfreertos.a`, `sections.ld` or the ESP-IDF version is another one (SHA-256, as in ADR-373).
- Check the finished image on every build. A new user of a moved function in internal memory gets a line with the reason in `KNOWN_CALLERS`, after reading its code.
- Lower the recorded value of `scripts/check_static_ram.py` in the same change.

### Must Not

- Move a function that ESP-IDF lists under `CONFIG_FREERTOS_PLACE_ISR_FUNCTIONS_INTO_FLASH`. That needs flash chips that can pause a write, and our framework does not use that.
- Change files of the shared framework packages.
- Give an interrupt `ESP_INTR_FLAG_IRAM` when it calls a moved function.

### Exceptions

- The update program (safeboot) is a project of its own and keeps the script of the framework.

### Verification

- `tests/test_freertos_flash_3905.py`: the list, a stop on other framework files, each rule red once, and the real linker red without the change and green with it.
- The check is red on an image without the change.
- Bench on an Original OTGW with S3 module (PSRAM) and on an OTGW32 (no PSRAM), next to the build before: update of the firmware and of the web files over WiFi, writing files under load, OpenTherm timing and response times; no restart and no crash log.

## Alternatives Considered

- **A. Rebuild the framework with the setting.** The official way, with the same result. Rejected for the reasons in ADR-225: it changes packages that all projects share.
- **B. Take the object files out of the library**, as ADR-392 did for the ring buffer. Rejected: that moves whole files, and here one file holds functions that must stay next to functions that may go.
- **C. A shorter list of our own**, with only the large functions. Rejected: ESP-IDF tests its list, nobody tests ours.
- **D. Do nothing.** Rejected: this is the largest single piece of internal memory that no board needs.

## Consequences

**Benefits**

- 9,984 B more free internal memory on every board, without a change in what the firmware does.

**Trade-offs**

- The firmware file grows by 736 B.
- A moved function runs a little slower when its code is not in the flash cache. Queues and locks between tasks are among them. The bench compares this with the build before; that was not measured yet when Robert accepted this. The figures measured later are under Status.
- Another framework version stops the build until someone compares the list again.

**Risks and mitigations**

- *Risk*: code that runs while the cache is off calls a moved function. The unit then restarts with "Cache disabled but cached memory region accessed". *Mitigation*: the table above, the check on every build, and file writes under load on the bench.
- *Risk*: a call through a table of pointers in memory that is filled at run time is not seen by the check. *Mitigation*: the only such tables in use by an interrupt in internal memory are those of the WiFi and the Bluetooth driver, and both were followed in the image and the ROM. A bench run with WiFi and Bluetooth active during file writes covers the rest.

## Related Decisions

- **ADR-373 (the generated copy of the linker script)**: this adds one more change to that copy.
- **ADR-392 (ring buffer code in flash)**: the same aim for another library.
- **ADR-225 (our own copy of `esp_ipc.c`)**: `ipc_task` is one of the callers in the table.

## References

- TASK-3905. `scripts/freertos_flash_ld.py`, `scripts/check_freertos_flash.py`, `tests/test_freertos_flash_3905.py`.
- ESP-IDF 5.5.1: `components/freertos/linker.lf`, `components/freertos/Kconfig:559-573`, `components/spi_flash/cache_utils.c`, `components/spi_flash/spi_flash_os_func_app.c`, `components/esp_system/esp_ipc.c`, `components/newlib/src/locks.c`.
- `framework-arduinoespressif32-libs/esp32s3/qio_qspi/sections.ld:326-327`.
