---
id: "ADR-392"
title: "The ring buffer code runs from flash and unused flash chip drivers are left out by linker options"
status: "Accepted"
date: "2026-12-24"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
related:
  - "ADR-225"
  - "ADR-357"
  - "ADR-387"
  - "ADR-391"
topics:
  - "memory"
  - "build"
  - "dependencies"
components:
  - "Build"
  - "ESP-IDF libraries"
symbols:
  - "libesp_ringbuf.a"
  - "esp_flash_chip_mxic_opi"
  - "esp_opiflash_init"
  - "spi_flash_hal_gpspi_read"
  - "ESP_INTR_FLAG_IRAM"
  - "CONFIG_UART_ISR_IN_IRAM"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-392 The ring buffer code runs from flash and unused flash chip drivers are left out by linker options

## Status

Accepted, 2026-12-24.

## Status History

```yaml
status_history:
  - date: 2026-12-24
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal for TASK-3745 (RAM 5 of the audit of build 767)"
    changed_via: adr-kit
  - date: 2026-12-24
    status: Accepted
    changed_by: "User: Robert van den Breemen"
    reason: "Robert van den Breemen, typed 2026-12-24 02:37 in the coordinator session (2026-12-24T01:37:23Z): 'Alle ADR's die je nog wilt voorleggen, ben ik bij voorbaat akkoord mee.' He gave this in advance and did not read this text; the coordinator read it in full and agreed, 2026-12-24 02:58"
    changed_via: adr-kit lifecycle
```

## Context

Code that must run while the flash chip is being written stands in internal memory (IRAM). On the ESP32-S3 that room comes straight out of the memory that programs can use. The framework puts more there than we need:

- **Ring buffer code, 4,202 B.** It is there for programs that use a ring in an interrupt during a flash write. We have none. The interrupts of the drivers for the serial link and the USB (Universal Serial Bus) port that use rings are switched off during a flash write.
- **Drivers for octal flash chips, 2,096 B of code and about 700 B of data.** All our modules have quad flash. The module with octal memory that is planned for the OTGW32 (N8R8) has octal PSRAM (extra memory outside the processor), not octal flash (TASK-3528), so this does not affect it.
- **Driver for a second flash chip on another bus, 1,718 B.** No board has one.

The settings that leave this out belong to the prebuilt framework, and we do not rebuild that (ADR-225). ADR-225 replaced one framework file with our own copy. For this case there is a way without copies.

This is part 5 of the memory list in the audit of build 767. Robert, interactive 2026-12-23 14:12: "Alle geheugenbesparingen gebeuren asap. na RC1" and "EN voor RC3" (in the notes of TASK-3745).

## Decision

The linker leaves these parts out or places them in flash. We copy no framework code.

**1. Ring buffer code to flash.** The framework places that code by the name of its library file: everything from `libesp_ringbuf.a` goes to internal memory (`sections.ld:302`). A build script takes the object file `ringbuf.c.obj` out of that library and links it by itself. The rule then no longer matches, and the code goes to flash. It is the same code, byte for byte, and it follows the installed framework by itself.

**2. Unused flash drivers.** Ten linker options (`--defsym`) give the unused names another target, so that the linker does not fetch the drivers:

| Name | Target |
|---|---|
| `esp_flash_chip_mxic_opi` (octal chip in the table of chips) | `esp_flash_chip_generic`, which is the next entry in that table |
| `esp_opiflash_init` (start of octal flash) | `abort` |
| the eight functions `spi_flash_hal_gpspi_*` (second flash chip) | `abort` |

A call to one of the last nine stops the firmware at once. That can only happen on hardware that we do not support.

**Tested in a small program** (2026-12-24) that links the real framework libraries with the real `sections.ld`; it was not a build of the firmware:

| Link | Code in internal memory | Data |
|---|---|---|
| Today | 39,291 B | 2,644 B |
| With part 2 | 35,407 B (3,884 B less) | 1,944 B (700 B less) |
| With part 1 | 36,771 B; the ring functions are at a flash address | 2,644 B |
| With both | 32,887 B (6,404 B less) | 1,944 B |

The small program uses only a part of the ring code. In the firmware part 1 moves all 4,202 B.

**We support modules with quad flash only.** That was already so (`memory_type = qio_qspi`); now it is written down.

**What a user notices.** Nothing, except about 8.5 KB more free memory on every board (calculated).

## Decision Contract

### Must

- Use the object file from the installed framework. If it is not there, or if the library holds more than one object file, the build stops.
- Check the linker map after every build: the ring functions are at a flash address, and none of the three driver files is in the image.
- Check that no user of the ring runs during a flash write: no `ESP_INTR_FLAG_IRAM` in `src/`, no `CONFIG_UART_ISR_IN_IRAM` in the framework settings, and only the known users of `xRingbuffer*` in the map.
- Keep the options out of the update program (safeboot). It is a separate project with its own options (`safeboot/platformio.ini`), so it does not change. If it ever uses them, the check of the map covers it too.
- Stop at another version of the framework until both checks were read again (the same commit check as ADR-225).
- Land the two parts as two commits, so that each can be taken back alone.

### Must Not

- Change files of the framework itself: they are shared by all projects on the computer.
- Use a ring in an interrupt that runs during a flash write.
- Give a name another target when the firmware can reach it on a board that we support.

### Exceptions

- None.

### Verification

- The check of the map is red on a build of today and green after the change.
- The check of the users is red when a test adds `ESP_INTR_FLAG_IRAM` to a source file.
- Bench on every supported kind of board: start, update over WiFi, and writing files while the serial link is busy, without a restart and without lost lines.
- `check_static_ram.py` before and after on the same base; the recorded value goes down in the same change.

## Alternatives Considered

- **A. Our own copy of `ringbuf.c`, `spi_flash_chip_drivers.c`, `flash_ops.c` and `memspi_host_driver.c`,** as in ADR-225. Rejected: more than 2,000 lines of other people's code that we must compare again with every new framework.
- **B. Rebuild the framework with other settings.** Rejected for the reasons in ADR-225: it changes packages that all projects share.
- **C. Our own copy of `sections.ld` without the ring line.** Rejected: a file of almost 1,000 lines that changes with every framework version.
- **D. Only part 1 or only part 2.** Possible: they do not depend on each other. Together they give twice as much.
- **E. Do nothing.** Rejected: 8.5 KB of the tightest memory for hardware that we do not have.

## Consequences

**Positive:**

- About 8.5 KB more free internal memory on every board: 4.2 KB from part 1 and 4.2 to 4.5 KB from part 2 (calculated; the memory is given back in steps of 256 B).
- No framework code in our repository.

**Negative:**

- Ring functions become a little slower when their code is not in the cache of the processor. The interrupts that call them are in flash already.
- The build depends on names inside the framework. A new framework version can change them, and then the build or the check of the map stops.

**Risks and mitigations**

- *Risk*: a later change uses a ring in an interrupt that runs during a flash write; the unit would restart. *Mitigation*: the check of the users.
- *Risk*: someone puts a module with octal flash on a board. *Mitigation*: the firmware stops at the start instead of writing wrong data. It was not tested whether such a module gets that far today.

## Open Questions

- [x] Is there another open decision or lane on these parts? **Answered 2026-12-24 by otgw-architect:** no. Searched the ADR files of 337 branches and all work folders, and the changes that are not on dev in 285 lanes, for `xRingbuffer`, `ringbuf.c`, `spi_flash_oct`, `esp_flash_spi_init` and `CONFIG_SPI_FLASH_`: no hits.

## Related Decisions

- **ADR-225 (our own copy of `esp_ipc.c`):** the same aim, to change a prebuilt framework. A copy was needed there because the content changes; here only the place or the choice changes.
- **ADR-387 (unused parts of libraries are left out of the image):** the same idea for flash room.
- **ADR-391 (2 KB ring for OpenTherm lines):** a new user of the ring, from normal tasks only.
- **ADR-357 (board detection):** the planned N8R8 module has quad flash.

## Enforcement

- A new check on the linker map and on the users of the ring, with a test that shows both turning red. Guideline-level (`binding: false`), as ADR-225.

## References

- TASK-3745, TASK-3528.
- `framework-arduinoespressif32-libs/esp32s3/qio_qspi/sections.ld:302`; `sdkconfig.h:1456`.
- ESP-IDF 5.5.1: `spi_flash/spi_flash_chip_drivers.c:34-60`, `spi_flash/flash_ops.c:179-186`, `spi_flash/memspi_host_driver.c:23-77`, `spi_flash/esp_flash_api.c:495-530`.
- Sizes from the linker map of build 2.0.0-beta.792+958c09c.
