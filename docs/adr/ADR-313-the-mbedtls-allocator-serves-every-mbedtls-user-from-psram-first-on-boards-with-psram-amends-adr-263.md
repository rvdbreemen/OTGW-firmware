---
id: "ADR-313"
title: "The mbedTLS allocator serves every mbedTLS user from PSRAM first on boards with PSRAM (amends ADR-263)"
status: "Proposed"
date: "2026-12-02"
binding: false
gate: null
documents_shipped: false
verified_in: []
supersedes: []
superseded_by: null
topics:
  - "remote-telemetry"
  - "psram"
  - "mbedtls"
  - "tls"
  - "memory-allocation"
aliases:
  - "global mbedTLS allocator"
  - "flip review S7"
  - "mbedtls_platform_set_calloc_free"
components:
  - "mbedTLS allocator hook"
symbols:
  - "remoteTelemetryInstallTlsAllocator"
  - "remoteTelemetryTlsCalloc"
  - "remoteTelemetryTlsFree"
  - "TLS_INTERNAL_FLOOR"
context_scope: "selective"
format: "canonical"
---

<!-- markdownlint-disable MD025 -->

# ADR-313 The mbedTLS allocator serves every mbedTLS user from PSRAM first on boards with PSRAM (amends ADR-263)

## Status

Proposed, 2026-12-02. Guideline-level (ADR-080): checked by a bench run and a source check, no evaluate.py gate.

## Status History

```yaml
status_history:
  - date: 2026-12-02
    status: Proposed
    changed_by: "Agent: Claude (otgw-architect)"
    reason: "Initial proposal. Coordinator order 2026-12-02 12:37 (flip review S7): amend ADR-263 for mbedTLS only, with the evidence list before acceptance. Decision note OTGW-field-data/_comms/telemetry_S7_allocator_decision_2026-12-02.md (poc-dev), recommendation (a)."
    changed_via: adr-kit
```

## Context

Terms: mbedTLS (the TLS (Transport Layer Security) and crypto library inside ESP-IDF); PSRAM (pseudo-static random-access memory (RAM), the external RAM on the ESP32-S3 module); internal RAM (the chip's own dynamic RAM (DRAM), which every task, the WiFi driver and the heap reserve of ADR-030 share); WiFi supplicant (the part of the WiFi driver that does the WPA2/WPA3 key exchange).

The mbedTLS allocator hook was first added in `49a2c2b30` (2026-11-19, TASK-1963) and came to dev with lane/telemetry-flip-real on 2026-12-02. This ADR was first written against that lane at `935041a59`. On dev, the remote telemetry code installs one allocator for mbedTLS in the first lines of `setup()` (`OTGW-firmware.ino:268`, `RemoteTelemetryDevice.h:119` at origin/dev `ca016e563`):

- `mbedtls_platform_set_calloc_free(remoteTelemetryTlsCalloc, remoteTelemetryTlsFree)` replaces the allocator for every mbedTLS user in the image, not only for the telemetry upload.
- `remoteTelemetryTlsCalloc()` (`RemoteTelemetryDevice.h:104-117`) asks PSRAM first for every block (`REMOTE_TELEMETRY_TLS_PSRAM_MIN = 0`, `:102`). It falls back to internal RAM. A block of 4 KB or more is refused when it would leave less than 8 KB of internal RAM (`rtel::tlsInternalOk`, `TLS_INTERNAL_BIG = 4096`, `TLS_INTERNAL_FLOOR = 8192`, `RemoteTelemetryPolicy.h:85-89`, TASK-3001).
- Why it exists: with blocks up to 4 KB still in internal RAM, unit .63 ran out of internal RAM with BLE (Bluetooth Low Energy) on (comment at `RemoteTelemetryDevice.h:95-100`, poc.21, bench 2026-11-19).

Who else uses mbedTLS in this image:

- The WiFi supplicant: `CONFIG_ESP_WIFI_MBEDTLS_CRYPTO 1` in the pinned prebuilt libraries (`framework-arduinoespressif32-libs` 5.5.0+sha.9bb7aa84fe, `esp32s3/qio_qspi/include/sdkconfig.h:1145`; `qio_qspi` is our `board_build.arduino.memory_type`, `platformio.ini:26`).
- Any other esp-tls client in the image.

How the hook works in the pinned IDF (read 2026-12-02):

- The pinned libraries are built with `CONFIG_MBEDTLS_INTERNAL_MEM_ALLOC 1` (`qio_qspi/include/sdkconfig.h:1331`) and `CONFIG_SPIRAM_USE_MALLOC 1` (`:1049`).
- `esp_config.h:128-133` of the same package defines `MBEDTLS_PLATFORM_MEMORY` and, unless the custom mode is chosen, sets `esp_mbedtls_mem_calloc` only as the default pointer. So `mbedtls_platform_set_calloc_free()` can replace it at run time, which is what the hook does.
- ESP-IDF offers the same policy as a build option: `choice MBEDTLS_MEM_ALLOC_MODE`, `config MBEDTLS_EXTERNAL_MEM_ALLOC` ("External SPIRAM", depends on `SPIRAM_USE_CAPS_ALLOC || SPIRAM_USE_MALLOC`) in `components/mbedtls/Kconfig:3-33`. Read in the local `framework-espidf` package 3.50501 (IDF 5.5.1). The pinned Arduino libraries are 5.5.0 at 9bb7aa84fe; the choice block is the same in both versions (Open Questions, third item, answered 2026-12-07).
- The Kconfig help text says internal is "most preferred from security perspective". External SPIRAM is "also safe" on the ESP32-S3 when hardware flash encryption is on (`Kconfig:18-26`).
- The Arduino framework ships these libraries prebuilt. Choosing `MBEDTLS_EXTERNAL_MEM_ALLOC` would mean rebuilding them. The run-time hook gets the same effect without that.

The conflict with ADR-263 (Accepted):

- ADR-263 Must Not: "Put buffers of other features in PSRAM under this ADR." The hook puts the WiFi supplicant's crypto blocks in PSRAM.
- ADR-263 Must Not: "Free and re-allocate these buffers during a boot (no allocation churn)." mbedTLS allocates and frees its blocks for each handshake and connection. So the hook makes churn in PSRAM the normal case.
- ADR-263 Must: allocate through one helper and keep the pointer for the life of the boot. mbedTLS does not work that way.

The header comment in the lane said "> 4 KB". The flip review (S7, 2026-12-02) found that it serves every block, and the comment was corrected in `f4ba22024`.

## Decision

On a board with PSRAM, every mbedTLS allocation in the image may come from PSRAM first, with internal RAM as the fallback, through the one run-time hook `remoteTelemetryInstallTlsAllocator()`. This amends ADR-263 for mbedTLS only. ADR-263's once-at-init rule and its other-features ban stay in force for everything else.

1. **Scope.** The amendment covers mbedTLS blocks only, of every mbedTLS user (the telemetry upload, the WiFi supplicant, any esp-tls client). It is the one exception to ADR-263's "other features" and "no churn" rules: mbedTLS allocates and frees per connection, and that is allowed in PSRAM.
2. **One hook, installed once.** The hook is installed in `setup()` before the first mbedTLS user. No other code calls `mbedtls_platform_set_calloc_free()`.
3. **Without PSRAM.** On a board without PSRAM the PSRAM attempt fails and the block comes from internal RAM, as with the stock allocator.
4. **The internal floor.** The internal fallback keeps the TASK-3001 floor (a block of 4 KB or more never leaves less than 8 KB of internal RAM). The floor applies to every mbedTLS user, the WiFi supplicant too. The bench run below has to show that a WiFi join never meets it.
5. **Run-time hook, not the Kconfig option.** The prebuilt libraries keep `CONFIG_MBEDTLS_INTERNAL_MEM_ALLOC`, and the hook overrides it at run time. `MBEDTLS_EXTERNAL_MEM_ALLOC` would give the same placement but needs our own build of the framework libraries.
6. **No code change until accepted.** The hook code on dev, which came from the lane (Context), is what this ADR describes. Until the evidence below is in, no further allocator change is made (decision note, item 5).

## Decision Contract

### Must

- Install the mbedTLS allocator once, in `setup()`, before any mbedTLS user, and only through `remoteTelemetryInstallTlsAllocator()`.
- Try PSRAM first and fall back to internal RAM. Free every block with `heap_caps_free()`, which frees a block from either heap, also one allocated before the hook was installed.
- Keep the TASK-3001 internal floor for large blocks, and count each refusal (`remoteTelemetryTlsRefused`, shown in health).
- Say in the hook's header comment that it serves every mbedTLS user, and name this ADR there.

### Must Not

- Allocate any non-mbedTLS buffer in PSRAM under this ADR. Those stay under ADR-263 or ADR-053.
- Install a second allocator or call `mbedtls_platform_set_calloc_free()` anywhere else.
- Change the prebuilt framework libraries' sdkconfig to get this behaviour.

### Exceptions

- None.

### Verification

Bench run by otgw-bench-tester on the build that carries the hook. Each item is compared with the same build without the hook (the stock allocator), or with a dev build without telemetry:

1. A unit with PSRAM:
   - WPA2 join after boot, and 10 forced reconnects (AP restart or deauth). No failed join, and join times in the same range.
   - WPA3 (SAE) join, if a WPA3 network is available on the bench. Otherwise record it as not tested.
2. An OTA (over-the-air) update while a telemetry TLS session is open. The OTA completes and the unit boots the new image.
3. LittleFS writes (a settings save, the 15-minute state file) during a TLS handshake. No crash and no cache-disabled exception in the core dump.
4. Internal heap: minimum free and largest block over at least 2 hours, with the hook and without it. The hook must not make them worse.
5. A board without PSRAM, which also gets the hook (`OTGW-firmware.ino:268` installs it without a PSRAM check): WiFi join, 10 reconnects and an MQTT (Message Queuing Telemetry Transport) session behave as without the hook. Every block comes from internal RAM. `remoteTelemetryTlsRefused` stays 0, so the floor never refused a supplicant block.
6. `remoteTelemetryTlsRefused` and `lost_*` in `/api/v2/health` are read at the end of each run.

## Alternatives Considered

- **(b) Scope the allocator to our own TLS contexts only.** Give the telemetry connection its own allocator (a per-connection or esp-tls hook) and leave the supplicant on the stock allocator. Not chosen: mbedTLS has one global calloc/free pair, so scoping needs a larger change in a PoC-proven path. It brings new risk and has no measured gain over (a). It also puts the supplicant's blocks back in internal RAM, which is the pressure the hook was made to relieve.
- **The Kconfig option `MBEDTLS_EXTERNAL_MEM_ALLOC`.** Same placement, chosen at build time. Not chosen: our Arduino framework libraries are prebuilt with `CONFIG_MBEDTLS_INTERNAL_MEM_ALLOC`. Rebuilding them is a much larger build change than one run-time hook. It would also put every block in PSRAM with no internal fallback and no floor.
- **PSRAM only above 4 KB (poc.20).** Not chosen: the blocks up to 4 KB (parsed roots, peer chain, TLS context, bignums) starved internal RAM on .63 with BLE on (poc.21 comment, 2026-11-19).
- **Do nothing (keep ADR-263 as is).** Not possible with the code as it is: the hook breaks two Must Nots of an Accepted ADR, so either this ADR or option (b) is needed. The hook came to dev with the lane on 2026-12-02, while this ADR was Proposed.

## Consequences

**Positive:**

- Internal RAM keeps the ADR-030 reserve during a TLS handshake, also with BLE on (poc.21 evidence, to be confirmed by Verification item 4).
- One small hook, running in every esp32-combo build on dev since 2026-12-02 (first in the PoC builds), and the same placement that ESP-IDF itself offers as a build option.

**Negative:**

- The WiFi supplicant's crypto blocks move to PSRAM. PSRAM is slower than internal RAM, and it cannot be reached while the flash cache is off (during a flash write). Mitigation: Verification items 1 to 3. The supplicant runs in a task, not in an interrupt, so it is suspended during a flash write like other cached code. That is a reading of the IDF design, not a measurement, so item 3 has to show it.
- TLS secrets (session keys) sit in external RAM. The IDF Kconfig help prefers internal RAM for security unless flash encryption is on (`Kconfig:18-26`). This firmware does not use flash encryption (no `CONFIG_SECURE_FLASH_ENC_ENABLED` in the pinned `qio_qspi/include/sdkconfig.h`). Accepted: reading PSRAM needs physical access to the unit, and the same access reads the flash with the WiFi password. Robert weighs this when he accepts the ADR.
- On a board without PSRAM, the TASK-3001 floor now also applies to the WiFi supplicant. With less than about 12 KB of internal RAM free, a large supplicant block would be refused and the join would fail, where the stock allocator would have taken the last internal RAM. Mitigation: Verification item 5. If it ever refuses a supplicant block, the floor gets a PSRAM-only condition (no floor on boards without PSRAM).
- mbedTLS churn in PSRAM can fragment PSRAM over a long run, which can then fail the large telemetry buffers. Mitigation: those buffers are allocated once at init (ADR-263), before the first handshake. Verification item 4 also watches the largest PSRAM block.

## Open Questions

- [ ] The bench evidence of Verification items 1 to 6. Owner: otgw-bench-tester, on the first build that carries the hook. Robert chose to run this bench before the 2.0.0 stable: "A: bench voor de stable" (2026-12-11, interactive in the coordinator session, question 11, batch returned 14:25, relayed by the coordinator). Task: TASK-3215. The ADR goes to acceptance only after this evidence.
- [x] Robert accepts TLS session keys in PSRAM without flash encryption (Negative, second point). — **Answered 2026-12-03 by User: Robert van den Breemen:** Answered by Robert van den Breemen, interactive 2026-12-03 23:35, in the otgw-architect session: option A, 'accepteren': TLS session keys in PSRAM without flash encryption are accepted (the WiFi password already sits unencrypted in NVS). The ADR stays Proposed until the bench evidence of Verification items 1 to 6.
- [x] Compare the `MBEDTLS_MEM_ALLOC_MODE` choice block of the pinned 5.5.0 (9bb7aa84fe) with the 5.5.1 one read here. Only the Alternatives text depends on it. — **Answered 2026-12-07 by Agent: Claude (otgw-architect):** Identical. components/mbedtls/Kconfig of espressif/esp-idf at 9bb7aa84fe (the pinned 5.5.0 libs, committed 2025-12-15) and at tag v5.5.1 (9d5ecb2ede), both read through the GitHub contents API on 2026-12-07 00:5x: the block 'choice MBEDTLS_MEM_ALLOC_MODE' to 'endchoice #MBEDTLS_MEM_ALLOC_MODE' is lines 3-51 in both, diff empty, sha256 of the block 321da227a045... in both. The Alternatives text holds for the pinned version.

## Related Decisions

- **ADR-263**: amended. The mbedTLS allocator is the one exception to "other features" and "no churn"; the rest of ADR-263 is unchanged.
- **ADR-053**: unchanged. Every non-mbedTLS feature keeps static or once-at-init buffers.
- **ADR-218**: unchanged. The outbound TLS client runs only on boards with PSRAM; this ADR is about where its blocks, and the supplicant's, live.
- **ADR-030**: the internal heap reserve that the floor and the PSRAM placement protect.
- **ADR-302**: decision 7 (PSRAM gate and size); this ADR does not change it.

## References

- `src/OTGW-firmware/RemoteTelemetryDevice.h:95-119`, `src/OTGW-firmware/RemoteTelemetryPolicy.h:82-89` and `src/OTGW-firmware/OTGW-firmware.ino:268` at origin/dev `ca016e563`. This ADR first cited them at lane/telemetry-flip-real `935041a59`, as `RemoteTelemetryDevice.h:95-118` and `RemoteTelemetryPolicy.h:78-85`.
- `OTGW-field-data/_comms/telemetry_S7_allocator_decision_2026-12-02.md` (poc-dev decision note).
- `OTGW-field-data/_comms/telemetry_flip_review_2026-12-02.md` (S7) and `telemetry_flip_fixes_second_read_2026-12-02.md`.
- ESP-IDF `components/mbedtls/Kconfig:3-43` (local `framework-espidf` 3.50501, IDF 5.5.1).
- `framework-arduinoespressif32-libs` 5.5.0+sha.9bb7aa84fe: `esp32s3/qio_qspi/include/sdkconfig.h:1049,1145,1331`; `esp32s3/include/mbedtls/port/include/mbedtls/esp_config.h:128-133`.
- ESP-IDF documentation: https://docs.espressif.com/projects/esp-idf/en/v5.5/esp32s3/api-reference/kconfig-reference.html (`CONFIG_MBEDTLS_MEM_ALLOC_MODE`; link not opened in this session).
