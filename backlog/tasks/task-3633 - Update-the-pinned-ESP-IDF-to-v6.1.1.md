---
id: TASK-3633
title: Update the pinned ESP-IDF to v6.1.1
status: To Do
assignee: []
created_date: '2026-12-21T09:49:15Z'
updated_date: '2026-12-25T08:53:58Z'
field_updated_at:
  content: '2026-12-25T08:53:58.588Z'
labels:
  - build
milestone: 2.1.0
dependencies: []
priority: high
ordinal: 3621000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, DM 1584507320220524619, 2026-12-21 10:46: "Voer een taak op met prio hoog, voor het updaten van de ESP SDK naar https://github.com/espressif/esp-idf/releases/tag/v6.1.1". Robert, interactive 2026-12-21 10:48: "IDF update na 2.0.0, dus laat dat landen in 2.1.0". So: milestone 2.1.0, priority high within it, not before the stable 2.0.0. Facts from the repo: platformio.ini pins the pioarduino platform 55.03.35 (Arduino-ESP32 3.3.5); the IDF 5.5.1 comes inside the prebuilt framework-arduinoespressif32-libs (libs commit 9bb7aa84fe) and follows the Arduino core, it is not pinned on its own. So the question is which Arduino-ESP32 and pioarduino release carries IDF 6.1.x, and what it costs us. Research result is in the notes.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Feasibility research with primary sources (Espressif IDF v6.1.1 release, Arduino-ESP32 and pioarduino release lists, migration guides): links, versions and what exists today, written in the notes
- [ ] #2 Impact list per component with file and ADR: ADR-225 (esp_ipc_stack.c copy, version and stack gates), ADR-232 (AsyncTCP patch), ADR-185 (NimBLE sdkconfig wrapper), custom_sdkconfig lines, OpenTherm gptimer and RMT code (ADR-355), Ethernet driver, mbedTLS and esp-tls, HTTPClient, C23 and GCC 15 build, library pins
- [x] #3 Decision put to the maintainer with options and a recommendation: wait, move to the Arduino 4.0 line, or take the 3.3.x line on IDF 5.5.x first
- [ ] #4 Plan, before any migration starts, with these compatibility checks proven by a build and host tests (red then green) and a bench matrix on both board types: W5500 Ethernet driver (EthernetESP32), WiFiManager, AsyncTCP and ESPAsyncWebServer pins plus the ADR-232 patch, NimBLE-Arduino and the ADR-185 sdkconfig wrapper, webhook HTTPClient with any https URL (certificate verification default changed), esp_tls in the remote telemetry uploader under Mbed TLS 4.0, the custom_sdkconfig mbedTLS trim, the ADR-225 esp_ipc_stack.c gates, GCC 15 and C23 build, remaining IDF 6.0 migration pages (build system, networking, peripherals, system, wifi, protocols, storage, toolchain), esptool and platform package pins, flash size effect against the app slot
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-21 otgw-docs, research AC1 (read only, primary sources via the GitHub API, checked today). EXISTS TODAY: ESP-IDF v6.1.1 is a normal release (published 2026-11-16, not a pre-release). Arduino-ESP32 4.0.0 is built on IDF 6.1.1 (published 2026-11-19, marked Latest). pioarduino platform release 61.04.00 is built on Arduino 4.0.0 and IDF 6.1.1 (2026-11-19, Latest); 61.04.00-RC1 was IDF 6.1 (2026-09-23). The 3.x line goes on too: Arduino-ESP32 3.3.13 on IDF 5.5.6 (2026-11-17) and pioarduino 55.03.313 (2026-11-17); we pin pioarduino 55.03.35 (Arduino 3.3.5, IDF 5.5.1). So the answer to the open question: yes, a pioarduino platform on IDF 6.1.1 exists, and it comes with a major Arduino core jump (3.x to 4.0), not as a separate IDF bump.

Sources: github.com/espressif/esp-idf release v6.1.1; github.com/espressif/arduino-esp32 releases 4.0.0, 3.3.13 and the migration guide docs/en/migration_guides/3.x_to_4.0.rst; github.com/pioarduino/platform-espressif32 releases 61.04.00 and 55.03.313; ESP-IDF migration guides release-6.x/6.0 and 6.1 (security.rst read). Single-source caveat: the 4.0 breaking changes below come from the Arduino 3.x to 4.0 guide and the IDF 6.0 security page; the other IDF 6.0 pages (build system, networking, peripherals, system, wifi, protocols, storage, toolchain) were NOT read yet.

Breaking changes in the Arduino 4.0 guide that touch us: (1) NetworkClientSecure and esp-tls move to Mbed TLS 4.0 with PSA Crypto: legacy mbedtls_sha, aes, entropy and ctr_drbg calls are removed (a grep of our src found none), DHE and non forward secret RSA key exchange and curves under 250 bits are gone, which can break connections to old TLS 1.2 servers; our remote telemetry uses esp_tls directly (RemoteTelemetryDevice.h, esp_tls_conn_new_sync). (2) HTTPClient no longer skips certificate verification when no CA is given: HTTPS needs a CA, the built-in bundle (about 70 KB flash) or setInsecure(); our HTTPClient uses are in OTGW-Core.ino (webhook), check whether any URL is HTTPS. (3) Toolchain: GCC 15.1, C files compile as C23 (bool, true, false are keywords, empty parameter lists mean void), orphan linker sections are an error, stricter template diagnostics; we have one C file, esp_ipc_stack.c. (4) Removed IDF 5 headers (driver/rmt.h, timer.h, adc.h, i2s.h, esp_spiram.h and others): a grep of src and src/libraries found none; the OpenTherm library includes driver/gptimer.h (the new API). (5) The BLE library was rewritten (global BLE object, handles, lambdas); we use NimBLE-Arduino as an observer, so this matters only if we use the Arduino BLE wrapper: check.

Impact list per component (AC2, repo read; NOT built, nothing compiled): ADR-225 esp_ipc_stack.c is a copy of IDF 5.5.1 esp_ipc.c and has two hard #error gates (IDF version must be 5.5.1, CONFIG_ESP_IPC_TASK_STACK_SIZE must be 1024): both fire on IDF 6.1.1 by design; re-copy from 6.1.1, re-check whether the prebuilt default is still 1024 and whether the override is still needed, tests/test_esp_ipc_override_gate.py pins the platform and IDF commit. ADR-232 AsyncTCP 3.4.10 patch (scripts/patch_pio_libs.py, asynctcp_patch.py, patches/): needs a check that AsyncTCP and ESPAsyncWebServer pins compile on Arduino 4.0 and that the patch still applies. ADR-185 NimBLE sdkconfig wrapper (include/sdkconfig.h): tied to NimBLE-Arduino 2.5.1 and the libs' sdkconfig.h; re-check. custom_sdkconfig lines (platformio.ini, esp32-combo-trim and tlsdyn experiments, plus CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS notes): Kconfig names and the mbedTLS option set change with Mbed TLS 4.0; the TLS trim experiments would need redoing. OpenTherm timing: the library uses the gptimer driver (still valid); ADR-355 RMT TX is accepted but no rmt_ code is in the tree yet (epic TASK-3622 in progress), so the RMT driver choice should be made against the IDF 6 RMT API from the start or the epic lands first on 5.5. Ethernet (EthernetESP32 library, W5500) and WiFiManager 2.0.17: not checked, both depend on Network.h and the IDF netif layer. platform_packages and esptoolpy pins: not checked against 61.04.00.

Options for the decision (AC3), recommendation first. A (recommended): stay on pioarduino 55.03.35 for 2.0.0, and in 2.1.0 first take the 3.3.x line (55.03.313, IDF 5.5.6, no API break) if a bug fix is wanted, then plan the 4.0 jump as its own epic after the OT timing epic (TASK-3622) has landed, because the jump changes TLS, toolchain and the IPC override at once. B: go straight to 61.04.00 (IDF 6.1.1) in 2.1.0: matches Robert's order literally, cost is the full impact list above plus a bench matrix on both board types. C: build the IDF libs ourselves on 6.1.1 with the 3.3.x core: not realistic, Arduino 3.3.x is not built against IDF 6. Risk to name: the Mbed TLS 4.0 change touches remote telemetry and webhook TLS, which are field features. UNVERIFIED: no build or test was run; effort and flash size effect unknown (the 4MB app slot is nearly full, ADR-316). Next step is the maintainer's choice; AC2 stays open until the unread IDF 6.0 pages and the Ethernet, AsyncTCP and NimBLE-Arduino compatibility are checked.

Correction of two soft claims in the options note: 'no API break' for the 3.3.x line (55.03.313) is an expectation from the patch version number, not something I verified; and 'the 4MB app slot is nearly full' was not measured by me (ADR-316 grows the slot to 2368K), so treat the flash size effect as unknown.

2026-12-21 otgw-docs, decision relayed by the coordinator (Robert informed, he ordered the task and the milestone himself: DM 10:46, interactive 10:48): v6.1.1 lands in 2.1.0 through pioarduino 61.04.00 (Arduino-ESP32 4.0.0) as its OWN epic, AFTER the OT timing epic (TASK-3622) and after the stable 2.0.0; 2.0.0 stays on 55.03.35. The optional 55.03.313 stepping stone is decided at plan time (one extra rebuild of the breaking change surface against smaller steps). The needs-maintainer-ok label is removed for that reason. AC2 stays open until a build proves the compatibility items listed in AC4. The NOT verified list of the research note stands: nothing was built, W5500 Ethernet, WiFiManager, AsyncTCP, NimBLE-Arduino and the unread IDF 6.0 pages are unchecked.

2026-12-22 otgw-architect, found while reading for TASK-3628 (source and upstream only, nothing built): our W5500 Ethernet driver (IDF commit 9bb7aa84fe) can loop for ever on a corrupt receive length (esp-eth-drivers issue 151). The fix is ESP-IDF b37764cd1, in v5.5.6 and not in v5.5.4, so the optional stepping stone 55.03.313 (Arduino 3.3.13, IDF 5.5.6 per the research note above) would carry it. It does not explain the hang of TASK-3628, because sending goes on in that loop. Also to check at plan time: the late SEND_OK read (issue 198, fixed upstream 2026-12-14), the reset pulse of 100 us that upstream made 500 us (issue 178), and a socket that stays closed after a failed link-down (issue 201, still open).

Research of 2026-12-25, read only, nothing built:
- The note that no legacy crypto calls exist is wrong: RemoteTelemetryDevice.h uses mbedtls_sha256() and SATble.ino includes mbedtls/ccm.h; both headers are only private in TF-PSA-Crypto 1.1.0.
- Flash fit is the first risk: arduino-esp32 issue 13200 gives +81,296 B from 3.3.12 to 4.0.0 on ESP32-C6 (indication only); beta.883 leaves 65,392 B free in the app slot.
- Arduino 4.0.0 asks w5500 ^1.0.1, which probably lacks the RX length fix that IDF 5.5.6 (pioarduino 55.03.313) has.
- IDF 5.5 support ends 2028-01-21, 6.1 ends 2029-02-25.
<!-- SECTION:NOTES:END -->
