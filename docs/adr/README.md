# Architecture Decision Records (ADRs)

This directory contains Architecture Decision Records (ADRs) that document significant architectural choices made in the OTGW-firmware project.

## What are ADRs?

Architecture Decision Records capture important architectural decisions along with their context, alternatives considered, and consequences. They serve as historical documentation to help current and future developers understand why the system is built the way it is.

## Quick Navigation

**By Topic:**

- [Platform & Build System](#platform-and-build-system) (5 ADRs)
- [Network & Security](#network-and-security) (7 ADRs)
- [Memory Management](#memory-management) (13 ADRs)
- [Integration & Communication](#integration-and-communication) (9 ADRs, plus MQTT subsection of 32)
- [System Architecture](#system-architecture) (27 ADRs)
- [Hardware & Reliability](#hardware-and-reliability) (8 ADRs)
- [Development & Build](#development-and-build) (6 ADRs)
- [Core Services](#core-services) (6 ADRs)
- [Features & Extensions](#features-and-extensions) (10 ADRs)
- [Browser & Client](#browser-and-client-compatibility) (7 ADRs)
- [OTA & Updates](#ota-and-firmware-updates) (2 ADRs)
- [OTGW32 & Dual Platform](#otgw32-and-dual-platform) (15 ADRs)
- [SAT Subsystem](#sat-subsystem) (16 ADRs)
- [ADR Governance](#adr-governance) (1 ADR)

Counts above are advisory rather than hand-maintained; the canonical set is the per-section listing below.

**Foundational ADRs** (most referenced by other ADRs):

- **ADR-001:** ESP8266 Platform Selection (establishes hardware constraints)
- **ADR-004:** Static Buffer Allocation (referenced by 8 other ADRs; later extended by ADR-053)
- **ADR-007:** Timer-Based Task Scheduling (enables non-blocking architecture)
- **ADR-051:** Dual Encapsulating Structs for Settings + State (later amended by ADR-079, ADR-081)
- **ADR-080:** Binding ADR rules must have a CI gate (governance backbone for pattern-level ADRs)

## ADR Index

### Platform and Build System

- **[ADR-001: ESP8266 Platform Selection](ADR-001-esp8266-platform-selection.md)**  
  Why we chose ESP8266 over ESP32, Raspberry Pi, and other alternatives for the network controller platform.

- **[ADR-002: Modular .ino File Architecture](ADR-002-modular-ino-architecture.md)**  
  How the codebase is organized into multiple `.ino` files by functional domain while maintaining Arduino compatibility.

- **[ADR-082: ESP8266 Arduino Core 2.7.4 LTS pin (2.0.0 line)](ADR-082-esp8266-arduino-core-2.7.4-lts-pin.md)** 🆕  
  Pin Arduino Core to 2.7.4 for the 2.0.0 ESP8266 line; later Cores broke field stability around reboot reliability and PROGMEM alignment.

- **[ADR-083: PlatformIO as primary build system for dual-target firmware](ADR-083-platformio-as-primary-build-system.md)** 🆕  
  Supersedes ADR-014. PlatformIO `platformio.ini` is the primary build path for both ESP8266 and ESP32 targets in the 2.0.0 line; arduino-cli remains as a legacy fallback in `build.py`.

- **[ADR-128: Drop ESP8266 Support from the 2.0.0 Line (Supersedes ADR-082)](ADR-128-drop-esp8266-support-from-2-0-0.md)** 🆕  
  Accepted (2026-06-12). Drops ESP8266 support from the 2.0.0 line so it targets ESP32-S3 only; supersedes ADR-082. Unblocks the FreeRTOS + async concurrency model (ADR-123).

### Network and Security

- **[ADR-003: HTTP-Only Network Architecture (No HTTPS)](ADR-003-http-only-no-https.md)**  
  Why the firmware uses HTTP only (no HTTPS/TLS) and the security model for local network deployment.

- **[ADR-010: Multiple Concurrent Network Services](ADR-010-multiple-concurrent-network-services.md)**  
  Running HTTP, WebSocket, Telnet, and MQTT services simultaneously on different ports.

- **[ADR-032: No Authentication Pattern (Local Network Security Model)](ADR-032-no-authentication-local-network-security.md)** 🆕  
  Baseline local-network trust model for OTGW interfaces; partially superseded by ADR-056 for protected admin endpoints and secret-handling behavior.

- **[ADR-054: Optional HTTP Basic Authentication for Settings](ADR-054-optional-http-basic-auth.md)** *(Superseded by ADR-056)*  
  Historical introduction of opt-in Basic Auth for settings/admin operations before the broader protected-boundary and secret-handling contract was documented in ADR-056.

- **[ADR-056: Protected Admin Endpoint Security and Secret-Handling Contract](ADR-056-protected-admin-endpoint-security-and-secret-handling-contract.md)** 🆕  
  Defines the protected admin boundary, same-origin enforcement, password round-trip contract, OTA credential propagation, and local-network HTTP-only constraints.

- **[ADR-075: WiFi Reconnect Timeout Tuning](ADR-075-wifi-reconnect-timeout-tuning.md)** 🆕  
  Reconnect timeout restored to 30s after the v1.3.x regression (5s) caused repeated cancelled associations on ESP8266; aligns with the v1.2.0 baseline.

- **[ADR-143: Telnet + ser2net transport on AsyncTCP (AsyncSimpleTelnet) to remove loop-task socket-write blocking](ADR-143-async-telnet-ser2net-transport-asynctcp.md)** 🆕  
  Accepted. Moves the Telnet + ser2net transport onto AsyncTCP (AsyncSimpleTelnet) so loop-task socket writes no longer block; part of the ADR-123 async migration.

### Memory Management

- **[ADR-004: Static Buffer Allocation Strategy](ADR-004-static-buffer-allocation.md)** *(Superseded by ADR-053; its String rule now lives in ADR-180)*  
  How static buffer allocation prevents heap fragmentation and crashes on the memory-constrained ESP8266.

- **[ADR-053: Large Feature Buffer Static Allocation](ADR-053-large-feature-buffer-static-allocation.md)** 🆕  
  Extends ADR-004: large feature-specific working buffers must be declared as file-static globals (`static T buf;`), never heap-allocated with `new` — even for "allocate-once, never-free" patterns. Canonical example: MQTT Home Assistant auto-discovery uses the shared static `sLine` buffer for payloads and `cMsg` as the topic buffer in `MQTTstuff.ino`.
  **Amended by ADR-406** (Accepted 2026-12-25): the body of a web request may be allocated on the heap, once per request and at most 2560 bytes.
  **Amended by ADR-420** (Accepted 2026-12-26): the small graph ring may be one internal heap block of 2268 bytes, taken at boot and never freed, on a boot without a PSRAM ring.
  **Amended by ADR-421** (Accepted 2026-12-26): the 512-byte line buffer of the OpenTherm replay may be on the heap while a replay runs.

- **[ADR-180: Keep the Arduino String class out of hot-path source files](ADR-180-keep-the-arduino-string-class-out-of-hot-path-source-files.md)** 🆕 *(Accepted)*  
  Re-homes the 'no `String` in hot paths' rule from the superseded ADR-004: new code in source files whose names start with `SAT`, `MQTTstuff`, `restAPI`, `OTGW-Core` or `OTDirect` uses `char[]` buffers with `strlcpy()`/`snprintf_P()`. Guideline-level per ADR-080: `evaluate.py` reports each usage as WARN with its call site (10 known usages, all on on-demand paths).

- **[ADR-009: PROGMEM Usage for String Literals](ADR-009-progmem-string-literals.md)**  
  Mandatory use of PROGMEM (F() and PSTR() macros) to move string literals from RAM to flash memory.

- **[ADR-028: File Streaming Over Loading for Memory Safety](ADR-028-file-streaming-over-loading.md)**  
  Never load files >2KB into RAM; use streaming patterns to prevent memory exhaustion crashes.

- **[ADR-030: Heap Memory Monitoring and Emergency Recovery](ADR-030-heap-memory-monitoring-emergency-recovery.md)** *(Amended by ADR-089)*  
  Proactive heap monitoring with 4-level health system and adaptive throttling to prevent crashes.

- **[ADR-044: Global State — extern Declaration in Header, Definition in .ino](ADR-044-global-state-header-definition-pattern.md)** 🆕  
  `extern` declarations in headers + single definition in owning `.ino` to avoid ODR violations in any multi-TU build; applies to `msglastupdated[]`, `mqttlastsent[]`, `mqttPublishAllowed`, etc.

- **[ADR-089: Heap Tier Machine Contract](ADR-089-heap-tier-machine-contract.md)** *(Superseded by ADR-167 on `dev`; in force on `otgw-1.x.x`)*  
  Amends ADR-030: re-baselines tier thresholds to 1536/3072/5120 bytes (Crashevans field log evidence, TASK-344), adds fragmentation-aware promotion (`HEAP_FRAG_PROMOTE_MAXBLOCK` = 1536), adds tier-entry counters (`iEnteredLowCount`/`Warning`/`Critical`, TASK-346) with hourly retained MQTT publication. Three sub-rules CI-gated, two explicitly labelled guideline-level. Defense-in-depth peer with ADR-088. ADR-167 (Accepted 2026-07-31) found this tier machine to be ESP8266-era overhead unnecessary on the ESP32-S3-only `dev` branch, per TASK-956 soak evidence. TASK-1036 performed the removal on `dev`: thresholds reverted to ADR-030's 3072/5120/8192, fragmentation promotion deleted, consumer gating collapsed to CRITICAL-only, and the three CI gates retired. The tier-entry counters were deliberately kept as telemetry.

- **[ADR-090: Re-entrancy Guard Pattern for Shared Scratch Buffers](ADR-090-re-entrancy-guard-pattern-shared-scratch-buffers.md)** 🆕  
  Guideline-level ADR (per ADR-080: 2 instances in 1 file is below the recurrence bar for binding pattern-level enforcement; no CI gate). Documents the acquisition contract for file-scope or function-local-static mutable scratch state shared across re-entrant call paths in the cooperative ESP8266 model. Two existing exemplars in `MQTTstuff.ino`: RAII `MQTTAutoConfigSessionLock` (preferred for new code) and the `publishToSourceTopic` function-local `inUse` flag.

- **[ADR-121: Per-Consumer Heap Gating for the WebSocket Live-Log vs MQTT Publish](ADR-121-per-consumer-heap-gating-websocket-vs-mqtt.md)** *(Superseded by ADR-167 on `dev`; in force on `otgw-1.x.x`)*  
  Accepted (binding amendment to ADR-089). Splits heap gating per consumer: the WebSocket live-log yields under heap pressure while MQTT publishing keeps a lower floor, so the OT-hot path degrades gracefully instead of starving MQTT. ADR-167 (Accepted 2026-07-31) found this per-consumer split to be likewise unnecessary on the ESP32-S3-only `dev` branch; TASK-1036 removed it and retired `check_per_consumer_heap_gate`.

- **[ADR-167: Retire the ESP8266-Era Heap Tier Machine and Per-Consumer Gating on the ESP32-S3-Only Dev Branch](ADR-167-esp32s3-heap-tier-gating-removal-supersedes-adr089-adr121.md)** 🆕 *(Accepted)*  
  Documents the maintainer-authorized decision to retire ADR-089's tier machine and ADR-121's per-consumer WS/MQTT gating on `dev` (ESP32-S3-only), backed by TASK-956 soak evidence: a 6.7h synthetic-extreme run (alpha.286) and a 10h representative-load run (alpha.331+a82bfda) with `hd_min_max_block` never below 10,740 bytes and zero tier-entry/drop events in either run. Accepted 2026-07-31 on the maintainer's own accept-readiness review; the disclosed evidence limitations (10h vs the 24-72h originally scoped; no MQTT discovery republish traffic in the representative leg) stand as stated and were judged sufficient. The removal, and the retirement of the four `evaluate.py` gates, landed under TASK-1036.

- **[ADR-185: Make the NimBLE observer-only host trims effective through a project sdkconfig.h wrapper](ADR-185-make-the-nimble-observer-only-host-trims-effective-through-a-project-sdkconfig-h-wrapper.md)** 🆕 *(Accepted)*  
  A project-owned `include/sdkconfig.h`, found first via `-Iinclude`, includes the framework file with `#include_next` and redefines only host-side NimBLE values for the passive scan: peripheral and broadcaster roles off, one connection, one bond, no CCCDs, a 23-byte ATT MTU and smaller ACL and MSYS pools. The central role stays on because the host does not link without it; controller settings stay untouched.  
  **Amended by ADR-388**
- **[ADR-388: The BLE library is built without pairing and with the smallest write queue (amends ADR-185)](ADR-388-the-ble-library-is-built-without-pairing-and-with-the-smallest-write-queue-amends-adr-185.md)** 🆕 *(Accepted)*  
  Allows three `MYNEWT_VAL_*` values in `include/sdkconfig.h`: pairing off, the write queue and the GATT places at 1.

- **[ADR-141: Adopt ArduinoJson v7 for JSON on the ESP32-S3 2.0.0 line](ADR-141-adopt-arduinojson-v7-esp32s3.md)** *(Superseded by ADR-146)*  
  Short-lived decision to adopt ArduinoJson v7 for JSON on the ESP32-S3 2.0.0 line (reversing ADR-042); reverted to a hand-rolled streaming writer in ADR-146.

- **[ADR-145: Serve REST JSON via a chunked, pull-based response (no whole-response buffer)](ADR-145-chunked-pull-json-response-streaming.md)** *(Superseded by ADR-146)*  
  Served REST JSON via a chunked, pull-based response re-serialized per TCP window; retired when ArduinoJson was reverted in ADR-146.

- **[ADR-146: Revert ADR-141 — remove ArduinoJson, return to a hand-rolled streaming JSON writer (JsonEmit) on the ESP32-S3 REST path](ADR-146-revert-adr141-streaming-jsonemit-rest-esp32s3.md)** 🆕 *(Supersedes ADR-141, ADR-145)*  
  Accepted. Reverts ADR-141 and ADR-145: removes ArduinoJson and returns to a hand-rolled streaming JSON writer (JsonEmit) on the ESP32-S3 REST path.

- **[ADR-107: Emergency Heap Recovery Actions (2.0.0 platform variant)](ADR-107-emergency-heap-recovery-actions.md)** 🆕  
  Defines what `emergencyHeapRecovery()` does at HEAP_CRITICAL on the 2.0.0 platform: a rate-limited scheduler `yield()` for SDK free-pool housekeeping. Action 1 (drop the /ws clients) is partly superseded by ADR-295 (Accepted 2026-11-27): the recovery aborts their TCP connections instead of a WebSocket close.

### Integration and Communication

- **[ADR-005: WebSocket for Real-Time Streaming](ADR-005-websocket-real-time-streaming.md)**  
  Using WebSocket protocol on port 81 for real-time OpenTherm message streaming to web browsers.

- **[ADR-006: MQTT Integration Pattern](ADR-006-mqtt-integration-pattern.md)**  
  MQTT client implementation with Home Assistant Auto-Discovery for zero-configuration integration.

- **[ADR-031: Two-Microcontroller Coordination Architecture](ADR-031-two-microcontroller-coordination-architecture.md)** 🆕  
  Master/Slave architecture with ESP8266 as network controller and PIC microcontroller for OpenTherm protocol (serial communication, GPIO reset control, firmware upgrade capability).

- **[ADR-037: Gateway Mode Detection via PR=M Polling](ADR-037-gateway-mode-detection.md)** 🆕  
  Periodic polling (PR=M command, 30s interval with 60s cache) to detect gateway vs. monitor mode, with PS=1 impact on time sync suppression.

- **[ADR-055: Webhook Outbound HTTP Integration](ADR-055-webhook-outbound-http-integration.md)** *(Superseded by ADR-057)*  
  Historical record of introducing local-network outbound webhook support before retry, protected test-endpoint, and delivery policy were consolidated in ADR-057.

- **[ADR-057: Webhook Delivery, Retry, and Protected Test Endpoint Policy](ADR-057-webhook-delivery-retry-and-protected-test-endpoint-policy.md)** 🆕  
  Defines edge-triggered outbound webhook delivery, bounded timeout and retry behavior, local-only URL policy, and the protected webhook test endpoint; builds on ADR-048's non-blocking state machine.

- **[ADR-058: Non-blocking PIC Command/Response for PR= Queries](ADR-058-nonblocking-pic-command-response.md)** 🆕  
  Decouple PR= settings reads from the HTTP request handler so blocking PIC reads do not stall the webserver; queue the command, parse the response asynchronously.

- **[ADR-059: Ser2net Queue Awareness and Serial Bus Coordination](ADR-059-ser2net-queue-awareness.md)** 🆕  
  Detect ser2net traffic on port 25238 and pause the OTGW command queue for 2 seconds to avoid colliding writes; remove conflicting queue entries automatically.

- **[ADR-066: Thermostat Auto-Detection and Master Mode](ADR-066-thermostat-auto-detection-master-mode.md)** 🆕  
  Detect the absence of a thermostat at boot and switch to master/standalone MQTT mode so the gateway publishes useful data even without an upstream thermostat.  
  **Amended by ADR-376** (Accepted 2026-12-23): a thermostat that appears after boot ends master mode at its first valid frame; no reboot or manual switch is needed.

- **[ADR-376: OT-Direct switches from master mode to gateway mode at the first valid thermostat frame (amends ADR-066, supersedes ADR-241)](ADR-376-ot-direct-switches-from-master-mode-to-gateway-mode-at-the-first-valid-thermostat-frame-amends-adr-066-supersedes-adr-241.md)** 🆕 *(Accepted)*  
  Guideline-level (ADR-080). A thermostat that appears after boot ends master mode, whether auto-detect or the user chose it: gateway mode from the first valid frame, command state and boiler value cache kept, no way back until the next boot. Master mode chosen while a thermostat is connected is stored and not applied (TASK-1728).

#### MQTT

- **[ADR-040: MQTT Source-Specific Topics for OpenTherm Values](ADR-040-mqtt-source-specific-topics.md)** 🆕  
  Additive source-specific MQTT and HA discovery topics using nested `<metric>/<source>` paths with opt-in enablement (`MQTTseparatesources`) and backward-compatible base topics.

- **[ADR-052: MQTT Publish Eligibility and Reconnect Refresh Contract](ADR-052-mqtt-publish-eligibility-contract.md)** 🆕  
  Precise contract for first-seen, value-change, stale-refresh, and reconnect-reset behavior for normal MQTT topics plus combined and per-bit `msgid 0` status topics.

- **[ADR-062: Retained Discovery Verification via Wildcard Subscribe](ADR-062-retained-discovery-verification.md)** 🆕  
  Daily wildcard subscribe verifies retained HA discovery state on the broker, re-announces missing configs through the drip publisher, and tears down cleanly. RAM-tuned subscribe buffer.

- **[ADR-065: otgw-pic/ MQTT Subtree as Stable Public Topic API](ADR-065-otgw-pic-mqtt-subtree.md)** 🆕  
  Stable public topic API for PIC-derived state under `otgw-pic/`; clients should subscribe to this prefix rather than transient `otgw/` paths. Later partially generalised by ADR-084.

- **[ADR-077: Streaming MQTT HA Discovery Architecture](ADR-077-streaming-mqtt-ha-discovery-architecture.md)** 🆕  
  Streaming, bitmap-driven drip publisher replaces the static `mqttha.cfg` template; 309 configs across 80+ msgIDs without the 1350-byte staging buffer.

- **[ADR-078: MQTT Sub-command Dispatch Tables](ADR-078-mqtt-subcommand-dispatch-tables.md)** 🆕  
  `<topic>/set/<command>` handlers route through small dispatch tables instead of long if-else chains; centralises command registration.

- **[ADR-084: Generic OT-bus State MQTT Topics (amends ADR-065)](ADR-084-generic-ot-bus-state-topics.md)** 🆕  
  Generalises `otgw-pic/` to platform-neutral OT-bus state topics so OT-Direct (PIC-less) builds emit the same shape; partially breaks 1.4.x and pre-2.0.0 MQTT API consumers.

- **[ADR-088: MQTT Status Burst Windowing and Post-Burst Cooldown](ADR-088-mqtt-status-burst-windowing-and-cooldown.md)** 🆕  
  Pattern-level contract that brackets Status-frame fanout with `beginStatusBurst()`/`endStatusBurst()` and defers the discovery drip during the burst plus a post-burst cooldown bounded below the Status cadence. Three sub-rules are CI-gated; the timeout self-heal is explicitly labelled guideline-level.

- **[ADR-093: Home Assistant Discovery Retained-Config Orphan Cleanup](ADR-093-ha-discovery-retained-config-orphan-cleanup.md)** 🆕  
  Guideline-level under ADR-080 (one adopter today: BLE roster). When the firmware terminates the lifecycle of a previously advertised HA entity, it publishes a zero-byte retained payload to each discovery config topic via the same streaming primitives as the publish path. Documents the symmetry contract for `satBLEUnpublishDiscovery` in `MQTTstuff.ino` and the `bDiscoveryPublished` gate in `satBLERosterForget`.

- **[ADR-124: HA Discovery Seven-Device Topology — Dedicated OT-Core and Sensors Devices, Gateway via_device Hub](ADR-124-ha-discovery-seven-device-topology.md)**  
  **Superseded by ADR-140** (2026-06-15). **Supersedes ADR-122.** Expands the HA discovery device set to seven — `{Boiler, Thermostat, Gateway, Esp, Pic, Sat, Sensors}` — giving the OpenTherm-core (PIC `HAS_PIC` / OTDirect `HAS_DIRECT_OT`, named per hardware) and the physical hardware sensors (Dallas + S0) their own devices, and adding a Gateway `via_device` hub. The `via_device` addition is a deliberate divergence from HA core 2024.10 (which sets none, the reason ADR-122 §8 omitted it). Carries forward ADR-122's `haDeviceForEntity()` routing, two-axis legacy model, and migration design. Binding under ADR-080: `check_ha_discovery_device_routing` + golden-file test updated to seven devices in TASK-826.

- **[ADR-122: HA Discovery Five-Device Topology](ADR-122-ha-discovery-five-device-topology.md)**  
  **Superseded by ADR-124** (2026-06-05). The original five-device split `{Boiler, Thermostat, Gateway, Esp, Sat}` (TASK-648): HA-core-authoritative OT entity routing via the single auditable `haDeviceForEntity()` PROGMEM map, two independent legacy axes (`bLegacyMode` topology/unique_id; `bUseLegacyOtTopics` topic naming), bilateral replication, and orphan-cleanup migration. Routing engine and legacy model carried forward by ADR-124; only the device set, OT-core/sensors placement, and `via_device` omission are revised.

- **[ADR-097: MQTT Publish Gating by Source and Per-MsgID Slave-Echo Classification](ADR-097-mqtt-publish-gating-by-source-and-slave-echo.md)** 🆕  
  Constrains the legacy base topic to Write-Data only (no Write-Ack) and gates `/boiler` subtopic publication per MsgID via `bSlaveEchoesValue` in the OTlookup table. Prevents base-topic flapping and fake-zero `/boiler` readings for MsgIDs where the OT v4.2 spec defines the Write-Ack data byte as undefined. Refined by ADR-096 (worldview semantics, superseded by ADR-103).

- **[ADR-119: MQTT Source-Topic Sibling-Suffix Shape (renumbered from ADR-097)](ADR-119-mqtt-source-topic-sibling-suffix-shape.md)**  
  Superseded by ADR-098. **Number disambiguation:** originally filed as ADR-097, colliding with the still-live publish-gating ADR-097 directly above. Renumbered to ADR-119 on 2026-06-02 — the publish-gating ADR keeps 097 (it has ~13 firmware source refs and was itself already renumbered once, ADR-066 → ADR-097). Older Accepted/Superseded ADRs (095/096/098/101/105) and docs (`docs/api/MQTT.md`, the manuals, Domoticz/openHAB guides) still cite this decision as "ADR-097"; where the reference concerns **source-topic / discovery sibling-suffix shape** it means this document, ADR-119. Those frozen bodies are not rewritten, per the ADR immutability rule.

- **[ADR-101: Flat Per-Value MQTT Topics Over Aggregated JSON Payloads](ADR-101-flat-per-value-mqtt-topics-over-aggregated-json-payloads.md)** 🆕  
  Binding decision (owner: Robert van den Breemen, 2026-05-08): OTGW-firmware publishes one plain scalar per topic; aggregated JSON blobs on value topics are forbidden. HA auto-discovery metadata travels separately on `homeassistant/#` config topics. OT-Thing nested-JSON and Tasmota SENSOR-JSON dialects are explicitly not supported. Enforced by `adr-judge` pre-commit hook.

- **[ADR-102: HA Entity Availability Reflects the MQTT Link, Not OpenTherm-Bus Liveness (2.0.0)](ADR-102-ha-availability-reflects-mqtt-link-not-ot-bus.md)** 🆕 (Accepted; partly superseded by ADR-255 for the SAT simulation switch only)  
  2.0.0 sibling of dev ADR-074 (dev PR #583). HA entity availability (`avty_t` = base namespace topic) must reflect only the ESP↔MQTT link (birth/LWT); `publishOTGWConnectedState()` no longer overwrites it with OT-bus liveness, which flapped every HA entity (`DHW Control`/`Thermostat`/SAT cards most visibly). OT-bus liveness stays on the `otgw_connected` sensor. Binding pattern; CI gate pending under ADR-080 (TASK-623).

- **[ADR-157: SAT Heating-Source Selection Is Manual Configuration; Auto-Detect Is a Non-Control Hint](ADR-157-sat-heating-source-manual-config-auto-detect-is-non-control-hint.md)** 🆕 *(Accepted)*  
  Accepted (2026-06-29, TASK-943; Decision Maker: Robert, prompted by George on #dev-sat-mqtt). OpenTherm has no device-class field; the only "heat pump?" proxy is MsgID 3 HB bit2 "cooling supported" (spec v4.2:1606), which is lossy (heating-only heat pumps never set it; hybrid is invisible on one bus). So heating-source selection is **manual config** (`settings.sat.iHeatingSource`), authoritative for control; `AUTO` resolves to a safe gas-boiler profile (`satGetEffectiveHeatingSource`, SATcontrol.ino:204). Auto-detect is demoted to a **non-control telemetry hint** (`heating_source_detected`), read from the correct MsgID 3 bit2. Supersedes the TASK-891.8 auto-detect-drives-control behaviour (no prior ADR). Behaviour-neutral for the common case (MsgID 74 was absent, so AUTO already behaved as gas boiler). Guideline-level, no `evaluate.py` gate (ADR-080); related ADR-150/156, TASK-892/641 (out-of-band detection, deferred).

- **[ADR-156: Unified Off/Heat/Cool Home Assistant Climate Entity Derived from OpenTherm Status Bits](ADR-156-ha-climate-heat-cool-from-ot-status-bits.md)** 🆕 *(Accepted)*  
  Accepted (2026-06-27, TASK-939; 2.0.0 port landed commit `94890099`/alpha.279; 1.x origin `1.7.1-beta.2`, commit `7b2d3cdd`, GitHub #665). Replaces the heating-only `["off","heat"]` HA `climate` entity with a unified **`off`/`heat`/`cool`** entity driven by two new firmware-computed topics: `<pub>/hvac_mode` (`cool` when the master `cooling_enable` bit MsgID 0 HB bit 2 is set, else `heat` when the thermostat is connected, else `off`) and `<pub>/hvac_action` (`cooling`/`heating`/`idle` from the slave cooling/central-heating bits, **not** flame; `off` when disconnected). Mode is **reflective** (no `mode_command_topic`): the thermostat owns heat/cool switching (MsgID 3 HB bit 7) and re-asserts every ~7 s, so the OTGW mirrors it rather than fighting it. `modes` static `["off","heat","cool"]`, `mode_stat_t`/`action_topic` pass-through, `max_temp` 28→30; the single setpoint stays `TrSet` (MsgID 16). Rejects dual-setpoint `HEAT_COOL` (infeasible: OT carries one room setpoint + percentage cooling demand MsgID 7, never two bounds), mode-from-`ch_enable` (flickers heat↔off on demand cycles), and action-from-flame (false `heating` during DHW draws). Deliberately diverges from HA's `opentherm_gw` integration (single-element `_attr_hvac_modes` never reset + HEATING gated on `ch_active AND flame_on` freeze a heatpump on `cool`). Heating-only/gas-boiler users unaffected (cooling bits never set). Structural decision, no `evaluate.py` gate (ADR-080 structural split); references ADR-077/098/101/084/140/031.

- **[ADR-142: HA Discovery — Mark Unsupported MsgID Entities Unavailable via Availability List](ADR-142-ha-discovery-mark-unavailable-unsupported-msgids.md)** 🆕 *(Deferred to 2.1.0)*  
  Marks HA discovery entities for MsgIDs the boiler does not support as unavailable via an availability list, instead of advertising dead entities.

- **[ADR-094: Home Assistant Discovery State Reconciliation on OTA Upgrade (feature-2.0.0 port of ADR-067)](ADR-094-ha-discovery-state-reconciliation-on-ota-upgrade.md)** 🆕  
  Guideline-level per ADR-080. Per-device, firmware-driven removal of stale retained HA discovery configs across an OTA firmware transition; complements ADR-093's per-entity user-driven removal.

- **[ADR-095: bSeparateSources Makes Base and Source-Variant Entities Mutually Exclusive (feature-2.0.0 port of ADR-068)](ADR-095-bseparatesources-mutually-exclusive-base-and-source-variants.md)** *(Superseded by ADR-097)*  
  Flipped `bSeparateSources` from additive to mutually-exclusive base-vs-source entities to end duplicate HA entities; superseded by ADR-097.

- **[ADR-096: MQTT Source-Subtopic Worldview Semantics](ADR-096-mqtt-source-topic-worldview-semantics.md)** *(Superseded by ADR-103)*  
  Adopts the worldview model (each source subtopic shows what that device sees); superseded by ADR-103, which adds the proxy-answer (no-B) routing case.

- **[ADR-098: MQTT Discovery Topic Sibling-Suffix Shape (Supersedes ADR-097)](ADR-098-mqtt-discovery-topic-sibling-suffix-shape.md)** 🆕  
  Discovery topic identifiers adopt the sibling-suffix shape to satisfy HA's `discovery.py` TOPIC_MATCHER; supersedes ADR-097's nested-discovery carve-out.

- **[ADR-099: HA Discovery Friendly-Name Format](ADR-099-ha-discovery-friendly-name-format.md)** 🆕  
  Drops the hostname prefix and renders human-readable entity names (spaces, consistent acronym casing) instead of raw internal identifiers.

- **[ADR-100: JIT HA Discovery with Smart Reconnect (Port of dev ADR-073)](ADR-100-jit-ha-discovery-smart-reconnect.md)** 🆕  
  Stops the bulk republish of all 256 configs at every boot/reconnect; republishes only after an offline-threshold reconnect (broker-restart heuristic).

- **[ADR-174: Republish on-change gated MQTT state when Home Assistant comes back online](ADR-174-republish-on-change-gated-mqtt-state-when-home-assistant-comes-back-online.md)** 🆕 *(Accepted)*  
  When `homeassistant/status` goes `offline` and then `online`, the handler calls `requestMQTTRepublishAll()`, so a restarted Home Assistant does not sit on "unknown" until each value changes. A retained `online` replay triggers nothing, and discovery is untouched. Supersedes ADR-100.

- **[ADR-176: Publish a firmware-integrated cumulative DHW water total for the Home Assistant Energy dashboard](ADR-176-publish-a-firmware-integrated-cumulative-dhw-water-total-for-the-home-assistant-energy-dashboard.md)** 🆕 *(Accepted)*  
  A firmware-integrated cumulative DHW water total (`device_class: water`, unit L, `total_increasing`) so the Home Assistant Energy dashboard works without a helper. It integrates elapsed time multiplied by the MsgID 19 flow, persists in its own file with a bounded flash write rate, and keeps the same entity contract as the 1.x line. It is not a metrologically valid water meter. *(Amended by ADR-181: the PS=1 summary no longer feeds the total; by ADR-182: the entity is announced just in time; by ADR-183: the record of an unclean reboot is corrected.)*

- **[ADR-181: Count only boiler Read-Ack frames into the DHW water total, not the PIC PS=1 summary](ADR-181-count-only-boiler-read-ack-frames-into-the-dhw-water-total-not-the-pic-ps-1-summary.md)** 🆕 *(Accepted)*  
  Amends ADR-176: only boiler Read-Ack frames through `print_f88()` feed `dhw_water_total`. A PIC builds its PS=1 summary from stored values without their age, so a stale flow kept counting (80 L in 10 minutes in the harness). A PIC gateway in PS=1 mode adds no water, as on the 1.x line; its flow-rate sensor still updates.

- **[ADR-182: Announce the DHW water total just in time, after the first MsgID 19 sample of a boot](ADR-182-announce-the-dhw-water-total-just-in-time-after-the-first-msgid-19-sample-of-a-boot.md)** 🆕 *(Accepted)*  
  Amends ADR-176's boot-publish clause: faux id 241 is queued only after the first MsgID 19 sample of a boot (`queueNonOTDiscoveryIds()` decides, the `markAllMQTTConfigPending()` walk skips 241, the first 60 s publish queues it), as on the 1.x line. A gateway that never samples MsgID 19 shows no water entity.

- **[ADR-183: Record what an unclean reboot does to the persisted DHW water total](ADR-183-record-what-an-unclean-reboot-does-to-the-persisted-dhw-water-total.md)** 🆕 *(Accepted)*  
  Corrects ADR-176's answered question on partial regression: after an unclean reboot the published total can drop by under 10 L plus one minute of flow, which Home Assistant reads as a dip at 90% or more of the previous value and as a reset below it; the 1.x line starts from 0. ADR-176's decision to resume from the last persisted value stands.

- **[ADR-186: Vendor espMqttClient and make its socket write non-blocking](ADR-186-vendor-espmqttclient-and-make-its-socket-write-non-blocking.md)** 🆕 *(Accepted)* *(Amended by ADR-264: the copy comes from our fork)*  
  espMqttClient is vendored into `src/libraries/espMqttClient` and dropped from `lib_deps`. The only patch is `ClientSync::write()`, which sends with `MSG_DONTWAIT` and returns 0 when the socket buffer is full, so the loop task never waits on a slow broker. The threading model (ADR-131) stays as it is. *(Amended by ADR-187: the copy tracks upstream instead of pinning 1.7.2.)*

- **[ADR-187: Track upstream espMqttClient in the vendored copy instead of pinning 1.7.2](ADR-187-track-upstream-espmqttclient-in-the-vendored-copy-instead-of-pinning-1-7-2.md)** 🆕 *(Accepted)* *(Partly superseded by ADR-264: the source is our fork tag)*  
  The vendored espMqttClient follows an upstream release, or upstream `main` at a recorded commit when a needed fix is not released yet (first update: `de31cb2`, 1.7.3). The ADR-186 write patch is the only local change and is re-applied on every update, followed by the slow-broker bench test and a build of the three targets.

- **[ADR-265: Pace every deferrable MQTT bulk publisher through one shared pacer that limits packets per flush](ADR-265-pace-every-deferrable-mqtt-bulk-publisher-through-one-shared-pacer-that-limits-packets-per-flush.md)** 🆕 *(Accepted)*  
  One always-on pacer (`mqttPaceAllows()`: outbox depth, largest block, liveness) replaces the ad-hoc outbox gates (connect stages, post-connect window, override sweep, drip, SAT shadow gate, hourly stats pacer) for publishers that can wait. Event-driven publishers stay under ADR-088; the segment bound is Nagle (ADR-266). Amended 2026-11-25: four cuts before the 2.0.0 stable, each behind its own compile-time switch; the full contract after cut 4.

- **[ADR-264: Take espMqttClient from our fork as a vendored copy of a pinned fork tag (partly supersedes ADR-187, amends ADR-186)](ADR-264-take-espmqttclient-from-our-fork-as-a-vendored-copy-of-a-pinned-fork-tag-partly-supersedes-adr-187-amends-adr-186.md)** 🆕 *(Accepted)*  
  Robert's decision: rvdbreemen/espMqttClient is the source. `src/libraries/espMqttClient` is a byte copy of a pinned fork tag (first: `v1.7.3-otgw.1` = upstream de31cb2 + PR #191 + the TASK-1325 connect timeout) with a provenance hash test; back to upstream once it releases the same changes.

- **[ADR-266: Turn Nagle on for the espMqttClient socket, so one MQTT loop hands lwIP 2-3 segments instead of 16](ADR-266-bound-the-lwip-segments-one-espmqttclient-loop-creates-with-nagle-on-the-mqtt-socket-and-a-per-loop-publish-cap-as-backstop.md)** 🆕 *(Accepted)*  
  The library sets TCP_NODELAY, so every MQTT packet costs its own ~1.5 KB lwIP segment (up to 16 per loop). The fork gains `EMC_TCP_NODELAY` and the firmware builds with Nagle on. TASK-2949.5 bench (n=3 per arm, .61 and .63): send-queue high-water mark 16 -> 2-3, hd_min 0.7-6.3 KB -> 13.4-33.2 KB on .61, command echo unchanged. The per-loop PUBLISH cap of the first version is not adopted.

- **[ADR-267: Turn Nagle on for the WebSocket socket at connect so a slow reader cannot pin a full-segment buffer per small frame](ADR-267-turn-nagle-on-for-the-websocket-socket-at-connect-so-a-slow-reader-cannot-pin-a-full-segment-buffer-per-small-frame.md)** 🆕 *(Rejected 2026-12-24)*  
  Same lever as ADR-266, per connection on `/ws`: `setNoDelay(false)` at `WS_EVT_CONNECT`, the rest of port 80 keeps NoDelay. Up to 16 full-MSS buffers per slow reader (~24 KB) become about 4 (~6 KB). TASK-2954. Rejected by Robert: on an OTGW32 with beta.855 the lowest free memory stayed at 55 kB or more without Nagle (limit 10 kB), and Nagle made no difference (TASK-2999). Nagle stays off on `/ws`.

- **[ADR-103: MQTT Source-Topic Worldview Routing — Proxy-Answer (no-B) Refinement](ADR-103-mqtt-source-topic-proxy-answer-routing.md)** 🆕 *(Supersedes ADR-096)*  
  Distinguishes a proxy-answer `A` (no preceding `B`) from an answer-override `A`; a proxy `A` publishes to canonical, `_boiler`, and `_thermostat`. Supersedes ADR-096.

- **[ADR-104: MQTT Status Fan-Out — Drop Global Rate-Gate, Keep Per-Slot Heartbeat (2.0.0)](ADR-104-mqtt-status-fanout-drop-global-rate-gate.md)** 🆕  
  Removes the 250 ms global publish rate-gate that starved status slots; keeps the per-slot 60 s heartbeat with immediate change-detect publishing.

- **[ADR-105: MQTT — Publish HA-Core-Style Self-Describing Aliases for Capability, State, Type, and Fault Bits under `settings.mqtt.bPublishHaCoreAliases`](ADR-105-mqtt-ha-core-capability-flag-aliases.md)** *(Superseded by ADR-106)*  
  Default-off dual-publish of HA-core-style alias topics alongside OT-spec labels; superseded by ADR-106's mutually-exclusive naming toggle.

- **[ADR-106: MQTT Topic Naming Mode — New Self-Describing Names by Default, Legacy OT-Spec Names via `settings.mqtt.bUseLegacyOtTopics` (Mutually Exclusive)](ADR-106-mqtt-topic-naming-mode-new-default-legacy-toggle.md)** 🆕  
  Self-describing topic labels become the 2.0.0 default; `settings.mqtt.bUseLegacyOtTopics` flips back to legacy OT-spec names (mutually exclusive, breaking change).
  **Amended by ADR-416** (Accepted 2026-12-26): `supports_pump_control` and `supports_remote_water_filling` (until now `supports_remote_reset`) are ON when their bit is 0, because in the specification a 1 means "not"; the old names keep the bit as it is.

- **[ADR-416: The MQTT topics for pump control and remote water filling say ON when the boiler supports it, and supports_remote_reset is renamed (amends ADR-106)](ADR-416-the-mqtt-topics-for-pump-control-and-remote-water-filling-say-on-when-the-boiler-supports-it-and-supports-remote-reset-is-renamed-amends-adr-106.md)** 🆕 *(Accepted 2026-12-26)*  
  Guideline-level (ADR-080). Decided by Robert on 2026-12-26. Bits 4 and 6 of MsgID 3. The old entity `supports_remote_reset` is cleaned up; the raw byte `slave_configuration` and SAT do not change.

- **[ADR-108: MQTT connect() Socket Timeout Accepted as Known Main-Loop Sync-Blocker (2.0.0)](ADR-108-mqtt-connect-socket-timeout-as-accepted-sync-blocker.md)** *(Superseded by ADR-131)*  
  Accepted PubSubClient's synchronous `connect()` bounded by `setSocketTimeout(5)`; superseded by ADR-131 after espMqttClient made connect async.

- **[ADR-112: Pure JIT MQTT Discovery (2.0.0 sibling of dev ADR-073)](ADR-112-pure-jit-mqtt-discovery.md)** 🆕  
  Removes the remaining `markAllMQTTConfigPending()` boot/reconnect paths so discovery is emitted strictly just-in-time per observed MsgID.

- **[ADR-116: MQTT On-Change Publishing as the Default with One-Time Interval Migration](ADR-116-mqtt-on-change-publishing-default.md)** 🆕  
  Makes on-change publishing the default with a one-time migration of the legacy fixed-interval setting.

- **[ADR-118: Surface Gateway Overrides as Distinct Override State](ADR-118-surface-gateway-overrides-as-distinct-override-state.md)** 🆕  
  Publishes user-injected gateway overrides (`OT=`/`TT=`/`SW=`/`MM=`) to a distinct override topic so they stay visible even though the worldview gate keeps them out of canonical.
- **[ADR-438: The list of overrides always holds the value that the gateway put in (amends ADR-118)](ADR-438-the-list-of-overrides-always-holds-the-value-that-the-gateway-put-in-amends-adr-118.md)** 🆕 *(Accepted 2026-12-30)*  
  Guideline-level (ADR-080). For TASK-3981, in 2.0.3. After SW= or SH= the list showed the old value of the thermostat; now it shows the value of the gateway, as it does for the other commands. The main values on MQTT do not change.

### System Architecture

- **[ADR-007: Timer-Based Task Scheduling](ADR-007-timer-based-task-scheduling.md)**  
  Non-blocking timer-based task scheduling with 49-day rollover protection for cooperative multitasking.

- **[ADR-008: LittleFS for Configuration Persistence](ADR-008-littlefs-configuration-persistence.md)**  
  Using LittleFS filesystem with JSON files for configuration storage that survives firmware updates.

- **[ADR-036: Boot Sequence Initialization Ordering](ADR-036-boot-sequence-ordering.md)** 🆕  
  Deterministic 5-phase boot sequence (Hardware → Filesystem → Network → Application → OTGW) with critical dependency ordering (NTP before WiFi DHCP, webserver before MQTT).

- **[ADR-038: OpenTherm Message Data Flow Pipeline](ADR-038-opentherm-data-flow-pipeline.md)** 🆕  
  Synchronous fan-out architecture for OpenTherm messages (PIC Serial → processOT → MQTT + WebSocket + REST + Telnet) with per-consumer availability checks and bidirectional command flow.

- **[ADR-045: PS=1 Print Summary Parsing](ADR-045-ps1-print-summary-parsing.md)** *(Superseded by ADR-046)*  
  Historical record of the original PS=1 synthetic-frame design.

- **[ADR-046: PS=1 Summary Translation with Shared Publish Helpers](ADR-046-ps1-summary-translation-shared-publish-helpers.md)** 🆕  
  PS=1 uses a dedicated summary-translation path with strict parsing, centralized PS-mode helpers, and selective reuse of shared publish/state helpers.

- **[ADR-047: Non-Blocking WiFi Reconnect State Machine](ADR-047-nonblocking-wifi-reconnect.md)** 🆕  
  Cooperative reconnect state machine that retries without blocking the main loop and reboots after repeated failure.

- **[ADR-048: Non-Blocking Webhook State Machine with Retry](ADR-048-nonblocking-webhook-state-machine.md)** 🆕  
  Webhook delivery runs as a non-blocking state machine with bounded retry behavior to avoid stalling loop processing.

- **[ADR-050: Centralized API Route Dispatch Table](ADR-050-centralized-api-route-dispatch.md)** 🆕  
  `/api/v2` routing uses a dispatch table instead of a long conditional chain to keep endpoint registration centralized and maintainable.

- **[ADR-051: Dual Encapsulating Structs (Settings + State)](ADR-051-dual-encapsulating-structs.md)** *(Amended by ADR-079, ADR-081)*  
  Persistent configuration and runtime state are grouped into dedicated top-level structs to replace sprawling flat globals.

- **[ADR-086: Time-Boundary Helpers MUST Have Exactly One Call Site](ADR-086-time-boundary-single-caller-contract.md)** 🆕  
  `minuteChanged()` / `hourChanged()` / `dayChanged()` / `yearChanged()` are consume-on-read; calling them from more than one site silently drops boundary events. Renumbered from earlier ADR-064 to resolve duplicate numbering.

- **[ADR-130: PIC-UART Dedicated FreeRTOS Task as Sole OTGWSerial Owner (ADR-123 Phase 1)](ADR-130-pic-uart-dedicated-task-sole-serial-owner.md)** 🆕  
  Accepted (2026-06-13). Lifts the PIC UART runtime byte I/O onto a dedicated FreeRTOS task pinned to the app core, the sole runtime owner of `OTGWSerial` read/write; deletes the four-lines-per-call bound (`kMaxLinesPerDrain`, TASK-671). RX assembles lines onto the ADR-129 frame queue; TX uses a new value-copy `otTxQueue`; RX errors are detected in the task but reported loop-side to keep `OTGWState` single-writer. Task parks during a PIC flash (ADR-012 handshake) and on an OTDirect boot (ADR-127), gating on `isOTDirectEnabled()` so ADR-060 banner recovery survives. Refines ADR-123 §model-1's "high-priority task" to equal-to-loop priority for the Phase-1 (still-synchronous-networking) environment. First consumer of ADR-129; supersedes nothing. New CI gate `check_pic_uart_task_owns_serial`.
- **[ADR-366: A board in OT-Direct mode gets no PIC serial task and no PIC queues (amends ADR-130)](ADR-366-a-board-in-ot-direct-mode-gets-no-pic-serial-task-and-no-pic-queues-amends-adr-130.md)**: Accepted 2026-12-23 (Robert). The task and its two queues hold about 10 kB (calculated) on boards that have no PIC link. A Classic whose PIC did not answer keeps them.

- **[ADR-177: Keep the PIC byte stream verbatim from the serial task to every consumer](ADR-177-keep-the-pic-byte-stream-verbatim-from-the-serial-task-to-every-consumer.md)** 🆕 *(Accepted)*  
  The raw PIC payload travels from the serial task to every consumer as a (pointer, length) pair and is never handed to an API that expects a NUL-terminated string. An `adr-judge` regex rule blocks staged diffs that do.

- **[ADR-132: HTTP Stack on ESPAsyncWebServer with an Imperative-Push to Async-Pull Bridge (ADR-123 Phase 3)](ADR-132-async-web-server-and-imperative-push-bridge.md)** 🆕 *(Supersedes ADR-109)*  
  Accepted (2026-06-14). Moves the web stack off the cooperative `loop()` onto ESPAsyncWebServer (over AsyncTCP): one `AsyncWebServer server(80)` instantiated once (ADR-044) and exposed `extern` for WebSocket (seq10) and OTA (seq11); the four-deep `handleClient()` drain (TASK-817) and the `OTGWWebServer = WebServer` alias are deleted. Removes the sat-slider stall at the root (parallel sockets served on the AsyncTCP task, not one-per-loop-turn). New `webServerCompat.h` bridges the imperative-push JSON builders (`sendStartJsonMap` → N×`sendJsonMapEntry` → `sendEndJsonMap`) to the async pull/callback API via a file-static per-request context (safe under single-AsyncTCP-task serialization), send-exactly-once helpers, merged `argCompat()` semantics, and a body-capture hook. Bounded JSON streams via `AsyncResponseStream` (retiring ADR-109's `sTxBuf`); static files stream straight from LittleFS; the ~39 KB index streams chunked. ADR-056 auth/CSRF preserved verbatim. OTA is intentionally dark across the 865.9→865.11 seam. Supersedes ADR-109 (whose "do NOT migrate to AsyncWebServer" premise fell with ADR-128 dropping ESP8266). Proposed Phase-3 CI gate forbids `httpServer.`/`handleClient(`/`OTGWWebServer` in app files.
  **Amended by ADR-406** (Accepted 2026-12-25): there is no shared `g_requestBody` any more, each request keeps its own body, and only `/api` takes one.
- **[ADR-406: The body of a web request is kept with that request on the heap, at most 2560 bytes (amends ADR-053 and ADR-132)](ADR-406-the-body-of-a-web-request-is-kept-with-that-request-on-the-heap-at-most-2560-bytes-amends-adr-053-and-adr-132.md)** 🆕 *(Accepted)*  
  Bodies that arrive in pieces at the same time were mixed in one shared buffer (TASK-3859). Each request now allocates its own body once, at most 2560 bytes, and the library frees it with the request. An exception to ADR-053 for this one buffer; only `/api` takes a body.

- **[ADR-411: The body of a web request is kept only when 4096 bytes in one block stay free (amends ADR-406)](ADR-411-the-body-of-a-web-request-is-kept-only-when-4096-bytes-in-one-block-stay-free-amends-adr-406.md)** 🆕 *(Accepted 2026-12-26)*  
  The gateway keeps the body of a web request only when 4096 bytes in one block stay free after it, the limit below which the API sends no answer. Otherwise the connection is broken off. Gate: `test/host/test_rest_body_stale.py` (TASK-3859).

- **[ADR-133: WebSocket Live-Log on AsyncWebSocket at /ws on Port 80 (ADR-123 Phase 3)](ADR-133-websocket-live-log-on-asyncwebsocket-port-80.md)** 🆕 *(Supersedes ADR-005)*  
  Accepted (2026-06-14). The WebSocket half of ADR-123 Phase 3 (seq10): retires the dedicated port-81 `WebSocketsServer` (Links2004 / `WebSockets @ 2.3.6`) and streams the OpenTherm live-log over a single `AsyncWebSocket otLogWs("/ws")` attached to the shared port-80 `AsyncWebServer server` from ADR-132 (`server.addHandler(&otLogWs)`). No dedicated WebSocket port, no second TCP listener, no per-loop `webSocket.loop()` poll: the socket is serviced on the AsyncTCP task and `handleWebSocket()` becomes a 1 s timer doing only `cleanupClients()` plus the 30 s ADR-025 keepalive. `startWebSocket()` is now attach-once idempotent (guarded by `wsInitialized`) because it is called on every WiFi/Ethernet transition without tearing the server down. The parallel `wsClientCount` is deleted in favour of `otLogWs.count()`, and the connect cap flips to `count() > MAX_WEBSOCKET_CLIENTS` since AsyncWebSocket inserts the client before firing `WS_EVT_CONNECT`. All transmit paths route through `otLogWs.textAll()`; `sendLogToWebSocket()` keeps its `&& canSendWebSocket()` OT-hot-path heap gate verbatim (ADR-121 preserved). The Web UI swaps `WEBSOCKET_PORT = 81` / `ws://host:81/` for `WEBSOCKET_PATH = '/ws'` / `ws://host/ws` from `window.location.host`; ADR-025 Safari guard retained. Supersedes ADR-005 (dedicated port 81 + Links2004 server); the streaming concept survives, re-homed. Proposed Phase-3 CI gate forbids `WebSocketsServer`/`webSocket.loop(`/`broadcastTXT` in app files and `WEBSOCKET_PORT` in index.js.

- **[ADR-134: OTA Upload Handler on AsyncWebServer onUpload (ADR-123 Phase 3)](ADR-134-async-ota-upload-handler-on-asyncwebserver.md)** 🆕  
  Accepted (2026-06-14). The OTA half of ADR-123 Phase 3 (seq11), and the sub-phase that **closes the OTA seam ADR-132 opened** (which left firmware-over-WiFi intentionally dark across the 865.9→865.11 seam). Rewrites the ESP32 firmware-update upload handler (`OTGW-ModUpdateServer-esp32.h`) from the synchronous `HTTPUpload` `UPLOAD_FILE_START/WRITE/END/ABORTED` lifecycle onto the AsyncWebServer `onUpload(filename,index,data,len,final)` callback, and attaches `/update` once to the shared port-80 `AsyncWebServer server` from ADR-132. `index==0` is start, `final==true` is end (the final chunk carries data + final, so write-then-finalize); the absolute `index` simplifies the merged-binary skip/limit math. Abort has no callback on async, so `request->onDisconnect()` drives the cleanup, guarded by `_updateFinalized` so a clean close does not double-act. Target detection moves off the (now-absent) multipart field name onto the `?cmd=0`/`?cmd=100` query param the form already posts (ADR-029 contract), with a `.littlefs.bin` filename-suffix fallback. The `/update` route is registered attach-once in `setupFSexplorer()` (guarded by `_routesRegistered`, the OTA analog of ADR-133's `wsInitialized` + ADR-044); `startWiFi()` keeps only `updateCredentials()` current on WiFi/Ethernet transitions. Carried over unchanged: merged-binary app-slot extraction (skip `0x10000`, limit `0x1E0000`), the I2C `0x26`/`0xA5` hardware-watchdog feed per write chunk (ADR-011) now on the AsyncTCP task, the `U_SPIFFS`/`U_FLASH` target split + LittleFS remount + `writeSettings`, the deferred-reboot-from-`loop()` contract (`requestDeferredReboot`, never `doRestart()` in the callback), and the four `logBootSignature` probes. Supersedes nothing; preserves ADR-029 (frontend XHR flow) and ADR-011 (watchdog). Proposed Phase-3 CI gate forbids `HTTPUpload`/`upload.status`/`_server->on(` scoped to `OTGW-ModUpdateServer-esp32.h` only.

- **[ADR-137: Defer Outbound HTTP Initiated From an Async Handler to loop() Context](ADR-137-defer-outbound-http-from-async-handlers.md)** 🆕 *(Amends ADR-132)*  
  Accepted (2026-06-14). Generalizes ADR-132's "no blocking work on the AsyncTCP task" rule from response generation to **outbound HTTP**. After the 865.9 async web migration, two PIC seams still ran blocking `HTTPClient` calls to `otgw.tclcode.com` on the AsyncTCP task: the **auto-firing** `/api/v2/pic/update-check` HEAD (fired on PIC-tab open) and the `/pic?action=refresh` GET+`writeToStream` hex download. Because that one task services all HTTP plus the ADR-133 live-log WebSocket and shares lwIP, a multi-second (or unreachable-host timeout) outbound call froze the whole web stack, worse than the pre-865.9 sync server where it stalled only one loop turn. Both are now **deferred to loop() context** via the existing `handlePendingUpgrade()` single-slot bridge (ADR-134's pattern): the async handler validates + QUEUES (`queuePicUpdateCheck`/`queuePicRefresh`, one-at-a-time `pendingPicHttpJob`) and returns immediately (`status:"checking"`/`"started"`, or `409 busy`); the loop()-context worker `handlePendingPicHttp()` performs the `HTTPClient` work off the network task and caches the result in `state.pic` (`sLatestFw`/`iUpdateCheck`); the frontend re-polls (`pollPICUpdateCheck`/`pollPICRefresh`). Timeouts are bounded (`PIC_HTTP_TIMEOUT_MS` 5 s, `PIC_HTTP_DOWNLOAD_TIMEOUT_MS` 15 s) under the 30 s TWDT (ADR-135), `feedWatchDog()`-bracketed. ADR-132's body/Status/Enforcement gate untouched; amends ADR-132, mirrors ADR-134, depends on ADR-135. Enforcement is `llm_judge:true` (the rule is call-graph reachability — blocking primitives stay legal inside the loop worker — not a line-symbol). Chose loop-defer over a transient FreeRTOS worker task (ADR-136's webhook shape) for KISS, since the PIC seams are rare, manual, one-at-a-time.

- **[ADR-138: PIC-UART Control-Method Park Handshake, TX Requeue-to-Front Ordering, and Progress-Path Heap-Gate Decision](ADR-138-pic-uart-control-method-park-and-tx-ordering.md)** 🆕 *(Amends ADR-130 and ADR-133)*  
  Accepted (2026-06-14). ADR-130 follow-up closing residual PIC-UART task-coupling gaps the sole-owner byte-I/O gate cannot catch by construction. **(A) Control-method UART access must run parked.** Two vendored `OTGWSerial` control methods drive the UART data line: `resetPic()` (direct `GW=R` write + reset-GPIO toggle + `delay(100)`) and `detectPIC()`'s `find(ETX)` (a `Stream` read loop). Called loop-side while the PIC task is **unparked** (`resetOTGW()` via ser2net `GW=R` and MQTT `resetgateway`, and `detectPIC()` via the manual `'p'` telnet debug command), the loop becomes a second concurrent UART owner. A new unconditional `g_picResetInProgress` flag is OR-ed into `picSerialTaskShouldPark()`; `resetOTGW()` and `detectPIC()` now raise it and `waitForPICTaskParked()` before the direct access (the whole `resetPic()`+`find(ETX)` span for `detectPIC`), so as of TASK-865.15 there is **no remaining unparked direct-UART loop path**. Boot calls run before `startPICSerialTask()`, so the park is a no-op there. **(B) TX requeue-to-front ordering invariant.** A flow-control short write re-queued the popped chunk to the **back** of `otTxQueue`; the loop-side ser2net relay enqueues 1 byte per `OTTxMsg` concurrently, so a relay byte could jump ahead and interleave a command's bytes (silent corruption). Now re-queued to the **front** via a new `platformQueueSendToFront()` shim (over `xQueueSendToFront`), restoring strict FIFO. **(C)** sim-mode entry parks before the loop-side `picSerialFlushRx()`. **(D)** `fwupgradestep()` dedupes the progress WebSocket on integer-pct change (~101 frames/flash, not a per-callback firehose) and is **consciously NOT routed through the ADR-121 heap gate** (progress is operation state not a droppable log line; `fwupgradedone()` sends completion independently): the note this ADR adds to ADR-133. ADR-130's byte-I/O gate and both amended ADRs' bodies/Status are untouched and still pass; `platformQueueSendToFront` follows ADR-120 (shim first, called unguarded). Enforcement is `llm_judge:true` (the park/ordering/gate invariants are call-graph/semantic, not line-symbols).

- **[ADR-168: PIC Serial Link Binds Native UART0 on GPIO43/44; IDF Console Muted on the PIC Path](ADR-168-pic-serial-native-uart0-and-idf-console-mute.md)** 🆕 *(Accepted)*  
  Accepted (2026-10-15; proposed 2026-07-09). On the PIC path (esp32-classic / combo-with-PIC) the vendored `OTGWSerial` driver now binds the ESP32-S3's **native UART0** on GPIO43/44 (`HardwareSerial(0)`, commit ad7334846 / alpha.336) instead of UART1 via the GPIO matrix, which had ESP->PIC TX structurally broken on this hardware (every `PR=`/`GW=` command silently unanswered; `GW=R` could not even reset the PIC) while PIC->ESP RX worked, masked by the RX-only `fwreportinfo` banner callback. Second finding: the Arduino core's prebuilt sdkconfig keeps the primary IDF console on UART0 (`ARDUINO_USB_CDC_ON_BOOT=1` only moves Arduino's `Serial`), so esp_log/ROM output transmitted straight into the PIC (spurious `SE` responses; fatal inside the PIC-flash bootloader STX window). A new `platformMuteUart0Console()` shim (null vprintf + no-op putc1) is called on the PIC path before `OTGWSerial.begin()` (commit 8118d29c / alpha.337). Verified on-device: `PR=A` answers <50ms, `GW=R` resets the PIC (banner +57ms). Accepted residuals disclosed: eFuse-level ROM boot log still reaches the PIC at reset (harmless, `detectPIC` resets the PIC after), and the PIC-flash bootloader handshake STILL fails (deterministic non-STX byte <130ms after ETX; hardware measurement pending, TASK-972) -- this ADR fixes the command channel, it does not claim the flash works. Related: ADR-130, ADR-138, ADR-158. Enforcement: forbid `HardwareSerial(1)` in `OTGWSerial.cpp` + `llm_judge` for the mute-before-begin ordering.

- **[ADR-139: ETag + Bounded max-age as the Project-Wide Cache-Busting Standard for Web UI Static Assets (Retire ?v= Query Versioning and the Chunked Index Rewriter); Align AsyncTCP Task Config with the EMS-ESP32 Blueprint](ADR-139-etag-cache-busting-standard-and-asynctcp-task-config.md)** 🆕 *(Amends ADR-132; Supersedes ADR-026)*  
  Accepted (2026-06-15), guideline-level (ADR-080: no automated gate planned). Generalizes ADR-132's body-size routing into a **project-wide cache-busting standard for ALL web UI static assets**, and supersedes ADR-026's `?v=<fsHash>` conditional cache-busting mechanism. A field capture (`esp32-combo`, `alpha.192`) showed `GET /` hanging with no response while telnet, the loop, and REST (`curl /api/v2/device/info` returned JSON) were all alive, isolating the hang to the root-page path: the former hand-rolled `beginChunkedResponse` pull-callback that read the 39,791-byte `index.html` line-by-line and rewrote 8 versioned-asset tokens to carry `?v=<fsHash>` (residual bytes in `IndexEmitState`), novel flash-I/O-plus-rewrite code on the AsyncTCP task and the leading hang suspect. **Decision (primary):** make **stable plain-file URLs + ETag (= `getFilesystemHash()`) + `Cache-Control: public, max-age=60`** the standard for the shell AND the 8 JS/CSS sub-resources, retiring `?v=` query versioning on both sides (the chunked shell rewriter and `serveVersionedAsset`'s `?v=`-match logic). Assets are served by **library-managed file streaming** (`beginResponse(LittleFS, path)` / `AsyncFileResponse`, which reads `len`-sized chunks on demand, `WebResponses.cpp:817-819`: ADR-132's "never buffer the whole 39 KB on the fragmented heap" guarantee without the hand-rolled code and **without gzip**). **No gzip (maintainer directive):** the LittleFS image holds plain readable files, the build ships no `.gz` archives, and TASK-433's gzip disable is **affirmed, not reversed**; the heap concern is met by incremental streaming alone. **Critical nuance:** ETag is paired with a **bounded `max-age` (60 s, EMS precedent), NOT `no-cache`**: `no-cache` forces a conditional GET per asset every load, maximizing the parallel sub-resource requests behind the documented OTGW32 starvation (**bug-113**, the sat-slider stall); `?v=` immutable URLs had zero revalidation, so bounded `max-age` (zero requests within the window, then one cheap bodiless 304) is the mitigated middle ground. Trade-offs recorded: more sub-resource revalidation than immutable `?v=` (bounded 304 burst, knob = N; Alternative C build-time `?v=` is the fallback) and a 60 s shell-staleness window after reflash (the bounded version of ADR-026's Safari concern). The shell stays a **thin handler preserving `checkHttpAuth()`** (ADR-056; `serveStatic` has no auth hook); JS/CSS stay unauthenticated. **Decision (secondary, NOT the fix):** `-D CONFIG_ASYNC_TCP_RUNNING_CORE=1` added to the **global `[env].build_flags`** so `esp32`/`esp32-classic`/`esp32-combo` all inherit it (combo/classic rebuild flags from the global, not `[env:esp32]`; the hang was on combo). **Implemented** (TASK-865.9 follow-up): `serveVersionedAsset` rewritten to ETag + `max-age=60` plain-file-only with a `LittleFS.exists()` 404 guard; `sendIndex` now a thin `webBeginRequest`->`checkHttpAuth`->`serveVersionedAsset("/index.html")` handler with `IndexEmitState` + chunked rewriter deleted; `webSendFile` got the `LittleFS.exists()`->404 guard. Amends ADR-132 (immutable), supersedes ADR-026 (immutable); references ADR-123 (concurrency, Phase 3), ADR-056 (admin security preserved), ADR-128 (single-target). Accepted 2026-06-15: implementation done (the out-of-scope REST_STREAM_BUFFER_SIZE change pulled out as a separate decision); hardware confirmation of the `/`-hang fix + the 304-burst behaviour is field-validation, tracked via the curl root-page probe in `scripts/capture-mqtt-debug.bat` (TASK-866).

- **[ADR-163: Web UI Static Assets Use Cache-Control: no-cache (Always-Revalidate via ETag); Amends ADR-139's Bounded max-age](ADR-163-web-asset-cache-control-no-cache-amends-adr139.md)** 🆕 *(Amends ADR-139)*  
  Accepted (2026-06-30). Changes the `serveVersionedAsset()` `Cache-Control` value from `public, max-age=60` to `no-cache` (browser may store but MUST revalidate via the existing `ETag = getFilesystemHash()` every load); everything else in ADR-139 (ETag standard, stable URLs, no `?v=`, AsyncFileResponse streaming, AsyncTCP config) stays. Fixes TASK-958 ("OTA filesystem update succeeds but serves old assets"): bench repro on OTGW32 @192.168.88.39 proved the OTA write is correct (served `version.hash` flipped `a46e95a -> 03591d5`), but `max-age=60` let the browser serve cached old assets for up to 60 s without revalidating after the post-reboot reload. ADR-139's reason for choosing `max-age` over `no-cache` (per-load revalidation burst on the then single-connection server, bug-113) is mitigated: the 2.0.0 stack is async, and the 304 revalidation path is UNGATED by the ADR-147 file-serve gate (verified: 8 concurrent matching-ETag GETs -> 24/24 `304`, zero `503`). Also lands two TASK-958 defensive fixes: post-OTA reload cache-bust (`updateServerHtml.h`) and a post-write `/version.hash` existence check (`OTGW-ModUpdateServer-esp32.h`). Amends ADR-139 (immutable); references ADR-147, ADR-029/134.

- **[ADR-140: Single-Device HA Discovery Topology with Seven Categories in One Device (align 2.0.0 with the 1.6.x single-device model)](ADR-140-single-device-ha-topology-entity-category-clustering.md)** 🆕 *(Supersedes ADR-124)*  
  Accepted (2026-06-15), guideline-level (ADR-080: payload shape is field-validated). Reverts the 2.0.0 multi-device HA topology (ADR-124 seven-device split with `via_device` hub) back to **ONE device per hardware OTGW** after field testing found the multi-device layout confusing. **Mental model: 1 hardware = 1 IP = 1 MQTT device in HA.** The seven former device groupings (Boiler, Thermostat, Gateway, ESP, OT-Core, SAT, Sensors) survive as seven **categories** inside the single device, rendered as an entity-name prefix (the retained `deviceForOTId` classification repurposed from device-selection to category-selection); HA's native within-device sectioning is only three buckets (primary/Config/Diagnostic via `entity_category`), so seven native sections are impossible and the categories are a naming-prefix grouping, with `entity_category` kept as an orthogonal secondary layer. The seven-DEVICE emission is hard-removed (the seven `dev` blocks, `via_device`, per-device metadata, and the `deviceIntroduced[]` array); the `HaDevice` enum + `deviceForOTId` are kept and repurposed. Removes review finding F1 (the `deviceIntroduced[]` MEASURE-pass two-pass-determinism bug) by adopting the driver-set first-entity gate, and folds in F5 (escape hostname/manufacturer/model). Supersedes ADR-124 (immutable); ADR-106 topic-naming is orthogonal and untouched. Implemented via TASK-871 (collapse + F1/F5) and TASK-872 (category prefix). *(Amended by ADR-148, BLE probes only.)*

- **[ADR-148: BLE Sensors as Separate Home Assistant Child Devices via via_device (amend ADR-140's single-device rule for BLE probes only)](ADR-148-ble-sensors-as-ha-child-devices-via-device.md)** 🆕 *(Amends ADR-140)*  
  Accepted (2026-06-20), guideline-level (ADR-080: payload shape is field-validated). Narrows ADR-140's **single-device** rule for **BLE probes only**: where ADR-140 §1 forbids `via_device` and §2 puts BLE sensors as `sat_`-prefixed entities INSIDE the one OTGW device, the shipped BLE discovery (`satBLEPublishOneDiscovery`, `MQTTstuff.ino:2963`/`:2989`, TASK-871/872, commit 7e3da75d) instead emits **each BLE probe as its own HA child-device** linked to the main OTGW device by `via_device`. The maintainer (2026-06-20) decided to KEEP this: a BLE probe is a physically separate wireless sensor with its own battery/RSSI/identity, so a per-probe child device linked by `via_device` is truer to the physical topology and lets HA group/track each probe independently. **All non-BLE entities (`esp_`/`pic_`/`otd_`/`sat_` engine, `sensors_`) stay inside the single device exactly as ADR-140 specifies.** Does NOT revive ADR-124's seven-device split (which stays superseded); the `via_device` target equals the main device's `identifiers` (`uniqueId` = `NodeId` = `settings.mqtt.sUniqueid`), verified by a 2026-06-20 live-broker capture (105 entities under one device id, zero `via_device` with no probes present). Amends ADR-140 (immutable); references ADR-077 (streaming discovery, untouched).

- **[ADR-136: Retire / Simplify the WiFi-Reconnect, Webhook, and PIC PR= State Machines (ADR-123 Phase 4)](ADR-136-retire-simplify-wifi-webhook-pic-state-machines.md)** 🆕 *(Supersedes ADR-048; Amends ADR-047)*  
  Accepted (2026-06-14). The Phase-4 cleanup ADR-123 §Rollout named: retire the manual non-blocking FSMs that existed only because the cooperative loop forbade blocking. The three are NOT uniformly redundant. **ADR-058 (PIC `PR=`) is satisfied with no code change** — it is already fire-and-forget (`addCommandToQueue(...,true)` + async `handlePRresponse()`), and that queue is now the PIC task's TX ingress (ADR-130); `queryNextPICsetting()`/`handlePRresponse()` are byte-for-byte unchanged. **ADR-047 (WiFi) is amended and RETAINED in the loop** — `loopWifi()` does not block (`WiFi.begin()` is async, the poll is sub-ms), so per ADR-123 §model-3 it stays in `loop()`; it hosts four pieces of real product behaviour that survive untouched (bounded-retry-then-`doRestart()`, BETA `_VERSION_PRERELEASE` captive-AP fallback, `NET_ETHERNET` preemption early-return, and the issue-#525/TASK-432 no-`platformRestartDHCP()` rule). **ADR-048 (webhook) is superseded** — the one genuine blocker (synchronous `HTTPClient`) moves onto a dedicated `webhook` FreeRTOS task that may block; `evalWebhook()` keeps loop-side `evalTriggerBit()` edge detection + latest-state-supersedes and enqueues a self-contained value-copy `WebhookJob`; the lock-free sender runs the 3-attempt/30s backoff as real `platformTaskDelay`, expands `{vars}` at enqueue time (loop context, or a brief `OTStateLock` for the AsyncTCP test endpoint) so it never holds `OTStateLock` across the HTTP round-trip. `testWebhook()` now enqueues instead of blocking the AsyncTCP task; `webhookInFlight` preserves ADR-057 §5 one-pending-at-a-time. ADR-057 re-validated (isLocalUrl per send, ADR-004 error path, ADR-056 test-endpoint boundary all hold).

- **[ADR-123: 2.0.0 Concurrency Model — FreeRTOS PIC Task + Event-Driven Async Networking (ESP32-S3 only, ESP8266 dropped)](ADR-123-2-0-0-concurrency-model-async-modernization.md)** 🆕 *(Accepted)*  
  Accepted (2026-06-12). The 2.0.0 concurrency model: a dedicated FreeRTOS PIC-serial task plus event-driven async networking on the ESP32-S3; ESP8266 dropped (depends on ADR-128). Umbrella for the phased async modernization (ADR-129/130/131/132/133/134).

- **[ADR-129: OT-Frame Queue and OTGWState Mutex Foundation (ADR-123 Phase 1)](ADR-129-ot-frame-queue-and-state-mutex-foundation.md)** 🆕  
  Accepted (2026-06-14). Phase 1 foundation: an OT-frame queue plus an OTGWState mutex so the PIC task and loop can share state safely. First primitive the later phases build on.
  **Amended by ADR-391**
- **[ADR-391: OpenTherm lines wait in a 2 KB ring instead of 16 slots of 520 bytes (amends ADR-129)](ADR-391-opentherm-lines-wait-in-a-2-kb-ring-instead-of-16-slots-of-520-bytes-amends-adr-129.md)** 🆕 *(Accepted)*  
  Every line takes only the room it needs, so the queue takes 2 KB instead of 8 KB, and lost lines are shown in the device information.

- **[ADR-131: MQTT Engine on espMqttClient: Async Connect, Single Publish Chokepoint (ADR-123 Phase 2)](ADR-131-mqtt-engine-espmqttclient-async.md)** 🆕 *(Supersedes ADR-108)*  
  Accepted (2026-06-14). Phase 2: moves the MQTT engine to espMqttClient with async connect and a single publish chokepoint. Supersedes ADR-108 (sync connect blocker) on the ESP32 side.

- **[ADR-144: Move the AsyncTCP service task to core 0 (amend ADR-139's core-1 pin)](ADR-144-asynctcp-task-core-affinity-move-to-core-0.md)** *(Rejected)*  
  Rejected (2026-06-18). Proposed moving the AsyncTCP service task from core 1 to core 0 (amend ADR-139) to fix an under-load TWDT reboot; rejected after on-device testing. Kept for the decision trail.

- **[ADR-109: ESP32 REST Response Coalescing Buffer](ADR-109-esp32-rest-response-coalescing-buffer.md)** *(Superseded by ADR-132)*  
  Coalescing buffer on the synchronous ESP32 WebServer to cut REST chunk latency; obsolete once ESP8266 was dropped and the web stack moved to ESPAsyncWebServer. Superseded by ADR-132.

### Hardware and Reliability

- **[ADR-011: External Hardware Watchdog for Reliability](ADR-011-external-hardware-watchdog.md)**  
  I2C hardware watchdog chip that automatically resets the ESP8266 if firmware hangs or crashes.

- **[ADR-012: PIC Firmware Upgrade via Web UI](ADR-012-pic-firmware-upgrade-via-web.md)**  
  Safe PIC microcontroller firmware flashing through the Web UI with WebSocket progress streaming.

- **[ADR-060: PIC Availability Guard Pattern](ADR-060-pic-availability-guard-pattern.md)** 🆕  
  Central `isPICEnabled()` guard that disables all PIC-dependent code paths when no PIC is detected, with auto-recovery via banner detection. Enables single firmware binary for both PIC and non-PIC hardware variants.

- **[ADR-061: Unified ESP8266/ESP32 Platform Abstraction](ADR-061-unified-esp8266-esp32-platform-abstraction.md)** 🆕  
  Single source codebase compiles for both ESP8266 (PIC-based OTGW) and ESP32 (OTGW32, OT-Direct, SAT) via `platform.h` / `platform_esp{8266,32}.h` shims; SDK differences encapsulated behind a thin abstraction.

- **[ADR-149: Accept the LWIP TCP-pcb Connection Ceiling on the ESP32-S3](ADR-149-accept-lwip-tcp-pcb-connection-ceiling-esp32s3.md)** 🆕 *(Accepted)*  
  Keep the application-level connection mitigations (WebSocket cap, heap reject, REST inflight gate) and accept that an adversarial concurrent-connection flood exhausts the 16-entry LWIP pcb pool and triggers a TWDT reset; do not raise `CONFIG_LWIP_MAX_ACTIVE_TCP`. Grounded in an alpha.227 on-device A/B/C experiment (TASK-884). Complements ADR-147.

- **[ADR-135: ESP32 TWDT is the Primary Watchdog, External 0x26 Chip Demoted to Optional Secondary (Amends ADR-011)](ADR-135-twdt-primary-watchdog-external-0x26-optional-secondary.md)** 🆕  
  Accepted (2026-06-14). The ESP32 TWDT becomes the primary watchdog; the external I2C 0x26 chip is demoted to an optional secondary. Amends ADR-011.

- **[ADR-147: ESP32-S3 platform limits for concurrent webui static-file serving — keep LittleFS, guard the file-serve path, adopt the AsyncTCP config block](ADR-147-esp32s3-platform-limits-concurrent-webui-static-serving.md)** 🆕  
  Accepted. Accepts the ESP32-S3 platform limits for concurrent webui static-file serving: keep LittleFS, guard the file-serve path, and adopt the AsyncTCP config block. Complements ADR-149.

- **[ADR-159: Symmetric Presence-Gating of the External 0x26 Watchdog (Amends ADR-135)](ADR-159-symmetric-0x26-watchdog-presence-gating.md)** 🆕 *(Accepted)*  
  Proposed, guideline-level (ADR-080). Presence-gates the external 0x26 watchdog symmetrically (feed/arm only when present) instead of the unconditional feed. Amends ADR-135.

- **[ADR-165: Optimal request parallelism on ESP32-S3 v2 Web UI/REST: N*=2 confirmed by two-phase load test (TASK-1015)](ADR-165-optimal-request-parallelism-esp32s3-webui-rest.md)** *(Accepted 2026-07-06, superseded by ADR-300 2026-11-26)*  
  Documents the TASK-1015 two-phase load-test study (capacity curve + policy confirmation) on `esp32-classic`: N*=2 is the highest offered concurrency with zero incidents AND zero nominal-load 503s. Sets the shipped `REST_MAX_INFLIGHT`/`WEB_FILE_MAX_INFLIGHT` defaults to 2 and the CLAUDE.md cap rule. Complements ADR-149, ADR-147. The classic UI's client-side counterpart is ADR-184. Superseded by ADR-300: the REST cap is now up to 4 by memory need; the static-file cap of 2 carries over.

- **[ADR-184: Queue the classic UI's API requests at two in flight](ADR-184-queue-the-classic-ui-s-api-requests-at-two-in-flight.md)** 🆕 *(Accepted)*  
  The classic bundle sends every same-origin `/api/` request through one first-in-first-out queue with at most 2 in flight. The queue is a `window.fetch` wrapper at the top of `index.js`. `refreshDevTime()` sends at most one `device/time` request per 4 s. Measured on the bench: the page load and 5 thermostat page opens went from a peak of 8 in flight and 27 refusals to 2 and 0, and the markers loaded on 5 of 5 opens instead of 1. Corrects ADR-165's premise that the frontend already stayed within the cap; the v2 bundle is not covered. With ADR-192 the classic bundle is gone; the same queue now sits at the top of `v2.js` (TASK-1210). Amended by ADR-300: the queue size comes from the device (`rest_max_inflight`), 2 when it reports none.

- **[ADR-188: Cap the web connections that hold send data, so a request storm cannot starve the receive path](ADR-188-cap-the-web-connections-that-hold-send-data-so-a-request-storm-cannot-starve-the-receive-path.md)** 🆕 *(Accepted)*  
  The REST and static-file gates first refuse a new request with the cheap 503 while more than `WEB_MAX_TX_CONNECTIONS` (4) port-80 connections hold or can queue send data, minus the open `/ws` clients. The count comes from the `platformTcpTxHoldingOnPort()` shim; refusals are counted in `hd_webconn_503`. No library is changed.

- **[ADR-300: Admit REST requests by measured memory need, up to 4 in flight (supersedes ADR-165, amends ADR-184)](ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md)** 🆕 *(Accepted 2026-11-26, supersedes ADR-165, amends ADR-184)*  
  Route chosen by Robert on 2026-11-26 (question 16, answer A, DM 1575601390645157970). With nothing in flight one request is always admitted; with one or more in flight a new one is admitted while fewer than 4 are in flight, the largest free block is at least 8192 B and the free heap at least 8192 + 14336 B. The 16000/24000 maxblock thresholds go. The ADR-188 send cap stays 4, the static-file cap stays 2. The device reports `rest_max_inflight` in `/api/v2/health`; the v2 UI queue uses it, 2 when it is missing. Gate: host test `tests/test_rest_admission_rule.py` (red on the old rule). Accepted by Robert 2026-11-26 (interactive answer, relayed by the coordinator); boards without PSRAM get the same rule unmeasured (his answer to Open Question 2). Amended by ADR-325: `rest_max_inflight` reports what the memory rule admits at the moment of the health answer, and the web UI follows every health answer.

- **[ADR-325: rest_max_inflight reports what the memory rule admits now, and the web UI follows every health answer (amends ADR-300)](ADR-325-rest-max-inflight-reports-what-the-memory-rule-admits-now-and-the-web-ui-follows-every-health-answer-amends-adr-300.md)** 🆕 *(Accepted 2026-12-05, amends ADR-300)*  
  Route chosen by Robert on 2026-12-05 (DM 1578640062177083413, answer A to DM 1578630923279138818); accepted by Robert, answer A, DM 1578643907988693096. The health field `rest_max_inflight` reports what the memory rule admits at that moment: the base cap (4; a prerelease build: the `restcap` override) while maxblock >= 8192 B and free heap >= 22528 B, otherwise 1. The web UI applies it from every health answer instead of once at start. ADR-300's rule, constants and cap do not change. Gate: `tests/test_rest_advertised_inflight_3230.py` (TASK-3230).

- **[ADR-301: Patch ESPAsyncWebServer 3.11.2 so its mutex is a static FreeRTOS recursive mutex that cannot fail to be created, through patch_pio_libs like ADR-232](ADR-301-patch-espasyncwebserver-3-11-2-so-its-mutex-is-a-static-freertos-recursive-mutex-that-cannot-fail-to-be-created-through-patch-pio-libs-like-adr-232.md)** 🆕 *(Accepted 2026-11-27)*  
  At low heap a new /ws client's `std::recursive_mutex` can stay uncreated (libstdc++ ignores the failed `pthread_mutex_init`, IDF leaves the mutex word unset) and its first lock faults (K bench, TASK-3025). The patch swaps `asyncsrv::mutex_type` for a FreeRTOS recursive mutex in a static buffer, which needs no heap. Robert approved it (question 31, A) and the upstream PR; the red/green K bench is its Verification; the TASK-3119 handshake gate stays.
- **[ADR-393: A failed nothrow allocation really returns null, and the web server then refuses the connection](ADR-393-a-failed-nothrow-allocation-really-returns-null-and-the-web-server-then-refuses-the-connection.md)** 🆕 *(Accepted)*  
  Two small functions of our own replace the version of the compiler, which can restart the gateway when less than 100 B is left; one line in the web server library then refuses the connection.  
  **Amended by ADR-397**: not to be built alone.
- **[ADR-397: Three repairs in AsyncTCP so a connection is always cleaned up](ADR-397-three-repairs-in-asynctcp-so-a-connection-is-always-cleaned-up-amends-adr-232-and-adr-393.md)** 🆕 *(Accepted; amends ADR-232 and ADR-393)*  
  A refused connection leaves no event behind, a connection that breaks early does not stay in memory, and "connection broken" also arrives without free memory.

- **[ADR-394: A new request on a port that was just closed opens at once instead of waiting two minutes](ADR-394-a-new-request-on-a-port-that-was-just-closed-opens-at-once-instead-of-waiting-two-minutes.md)** 🆕 *(Accepted)*  
  The gateway forgets a finished connection as soon as a really new request arrives on the same port, so a page request no longer hangs; it uses a raw listener of lwIP, without a patch or a linker option.

- **[ADR-189: Abort a web connection on the ack timeout instead of closing it gracefully](ADR-189-abort-a-web-connection-on-the-ack-timeout-instead-of-closing-it-gracefully.md)** 🆕 *(Accepted)*  
  `webBeginRequest()` installs an ack-timeout handler that calls `AsyncClient::abort()`, which frees the queued send data at once and sends a RST the client sees immediately. Each abort is counted in `hd_weback_abort`. The timeout value and the AsyncTCP and ESPAsyncWebServer libraries stay unchanged.

### Development and Build

- **[ADR-013: Arduino Framework Over ESP-IDF](ADR-013-arduino-framework-over-esp-idf.md)**  
  Using Arduino framework for rapid development and rich ecosystem instead of low-level ESP-IDF.

- **[ADR-014: Dual Build System (Makefile + Python Script)](ADR-014-dual-build-system.md)** *(Superseded by ADR-083)*  
  Makefile for CI/CD and build.py wrapper for cross-platform developer convenience. Replaced by PlatformIO as primary in the 2.0.0 line.

- **[ADR-049: String Class Prohibition in Protocol Paths](ADR-049-string-prohibition-protocol-paths.md)** 🆕  
  Protocol hot paths use bounded char buffers instead of `String` to reduce heap fragmentation and peak RAM usage on ESP8266.

- **[ADR-074: ADR Audit — SAT Integration Phase](ADR-074-adr-audit-sat-integration-phase.md)** 🆕  
  One-time audit captured during the SAT integration phase to bring the ADR corpus in line with the SAT codebase; documents which decisions needed dedicated ADRs vs which were already covered.

- **[ADR-079: Per-component Type Headers (amendment to ADR-051)](ADR-079-per-component-state-settings-headers.md)** 🆕  
  One `<Component>types.h` file per subsystem bundles state + settings + enums; supersedes ADR-051's single-file struct layout (struct + Hungarian-prefix conventions retained).

- **[ADR-081: Types Merge into `<Component>stuff.h` When Both Headers Exist](ADR-081-types-merge-into-stuff-when-both-exist.md)** 🆕  
  Amendment to ADR-079: when a `<Component>stuff.h` already exists, types fold into it instead of creating a separate `<Component>types.h`. Prevents file-count bloat for components that already have a stuff sibling.

- **[ADR-175: Gate the OT coverage fixture on a lossless evidence source](ADR-175-gate-the-ot-coverage-fixture-on-a-lossless-evidence-source.md)** 🆕 *(Accepted)*  
  The OT coverage fixture gates topic presence on a lossless source: the broker, not the telnet log, so presence is an observation rather than a sample. Gating is source-aware (`mqtt_source` in the fingerprint), and comparing a broker baseline with a telnet run is refused.

- **[ADR-190: Build the LittleFS image from a minified staging copy of the web assets](ADR-190-build-the-littlefs-image-from-a-minified-staging-copy-of-the-web-assets.md)** 🆕 *(Accepted)*  
  `build.py` copies `src/OTGW-firmware/data/` to `.pio/data-staging/`, minifies `.js` with rjsmin and `.css` with rcssmin (both pinned in `requirements-build.txt`), and builds the LittleFS image from that copy; `data/` is never modified. HTML, binaries and files the firmware reads stay byte-identical. A minifier error fails the build; `--no-minify` builds an unminified image for debugging.

- **[ADR-194: Serve static text assets without an upload role from firmware flash](ADR-194-serve-static-text-assets-without-an-upload-role-from-firmware-flash.md)** 🆕 *(Accepted)*  
  Narrows ADR-190 and ADR-139. A text asset users never upload, whose content changes with the firmware, may live in PROGMEM instead of the LittleFS image: served through `serveProgmemAsset()` with an ETag of the firmware git hash plus path (`/settings-help.json`), or read internally (the built-in replay fixture, which an uploaded `/otgw_simulation.log` still overrides). Still no gzip; the UI shell, JS, CSS and fonts stay on LittleFS. TASK-1294 moved the LittleFS budget from 664 to 628 KiB (local tree; release images saved 20 KiB).

- **[ADR-202: Replace the two capture scripts with one Python capture tool behind thin launchers](ADR-202-replace-the-two-capture-scripts-with-one-python-capture-tool-behind-thin-launchers.md)** 🆕 *(Accepted)*  
  One standard-library Python program, `scripts/otgw_capture.py`, replaces the PowerShell payload of `capture-mqtt-debug.bat` and the bash + heredoc workers of `capture-mqtt-debug.sh`. The launchers only find a Python 3.9+, or on Windows bootstrap a SHA-256-checked embeddable CPython 3.12.10. MQTT uses the vendored paho-mqtt 2.1.0 wheel (zipimport) instead of `mosquitto_sub`. Each source degrades on its own and nothing is uploaded (TASK-1475; TASK-1473 parked).

- **[ADR-232: Patch AsyncTCP 3.4.10 with upstream fix 7befe25 at build time through the patch_pio_libs pre-hook](ADR-232-patch-asynctcp-3-4-10-with-upstream-fix-7befe25-at-build-time-through-the-patch-pio-libs-pre-hook.md)** 🆕 *(Accepted)*  
  Carries upstream AsyncTCP commit 7befe25 as a build-time patch on the registry copy of 3.4.10, applied by `scripts/patch_pio_libs.py` before the compile.

- **[ADR-237: Run the PlatformIO buildfs step in its own build directory so firmware objects survive between builds](ADR-237-run-the-platformio-buildfs-step-in-its-own-build-directory-so-firmware-objects-survive-between-builds.md)** 🆕 *(Accepted)*  
  The `PLATFORMIO_DATA_DIR` override of the buildfs step changed PlatformIO's project checksum, so the firmware and filesystem runs wiped each other's `.pio/build` and every build was cold. buildfs now runs with `PLATFORMIO_BUILD_DIR=.pio/build-fs` (TASK-1921). Gate: tests/test_build.py.

### Core Services

- **[ADR-015: NTP and AceTime for Time Management](ADR-015-ntp-acetime-time-management.md)**  
  Network time synchronization with AceTime library for comprehensive timezone and DST support.

- **[ADR-016: OpenTherm Command Queue with Deduplication](ADR-016-opentherm-command-queue.md)**  
  Command queuing system to prevent serial buffer overruns and eliminate duplicate commands.

- **[ADR-017: WiFiManager for Initial Configuration](ADR-017-wifimanager-initial-configuration.md)**  
  Captive portal for easy first-time WiFi setup without hardcoded credentials.

- **[ADR-018: ArduinoJson for Data Interchange](ADR-018-arduinojson-data-interchange.md)** *(Superseded by ADR-042)*  
  ~~Standardized JSON handling for settings persistence, REST API, MQTT, and WebSocket communication.~~

- **[ADR-042: Streaming JSON I/O — No ArduinoJson](ADR-042-streaming-json-no-arduinojson.md)** 🆕  
  Mandate streaming JSON helpers with global scratch buffers instead of ArduinoJson; eliminates ArduinoJson heap documents, avoids ArduinoJson-driven fragmentation, and fixes the settings-reset bug from buffer overflow.

- **[ADR-043: Reset-Pattern WiFi Recovery Trigger](ADR-043-reset-pattern-wifi-recovery.md)** 🆕  
  Triple-reset within a 10-second window forces WiFiManager configuration portal and clears saved WiFi credentials for deterministic recovery on ESP8266.

- **[ADR-238: On the ESP32-S3 the triple-reset WiFi recovery counts reset-button presses and power-ons alike](ADR-238-on-the-esp32-s3-the-triple-reset-wifi-recovery-counts-reset-button-presses-and-power-ons-alike.md)** 🆕 *(Proposed, supersedes ADR-043)*  
  The S3 gives the reset button and a power-on the same reset code (0x01), so both count: press reset or pull the plug three times, each within 10 s of boot. Software, USB, watchdog and system brown-out resets do not. Robert accepted that three quick power interruptions also wipe the WiFi (TASK-1930).

### Features and Extensions

- **[ADR-019: REST API Versioning Strategy](ADR-019-rest-api-versioning-strategy.md)**  
  URL path-based API versioning (v0/v1/v2) with indefinite backward compatibility.

- **[ADR-020: Dallas DS18B20 Temperature Sensor Integration](ADR-020-dallas-ds18b20-sensor-integration.md)**  
  OneWire-based multi-sensor temperature monitoring with MQTT integration and auto-discovery.  
  **Amended by ADR-430** (Accepted 2026-12-30): the names of the Dallas sensors stay in their own file, dallas_labels.ini, not in the settings file.

- **[ADR-021: S0 Pulse Counter Hardware Interrupt Architecture](ADR-021-s0-pulse-counter-interrupt-architecture.md)**  
  ISR-driven energy meter pulse counting with debounce logic and real-time power calculation.

- **[ADR-022: GPIO Output Control (Bit-Flag Triggered Relays)](ADR-022-gpio-output-bit-flag-control.md)** *(Superseded)*  
  Superseded by ADR-200. Stateless relay control based on OpenTherm status bit flags for external device activation.

- **[ADR-200: GPIO output trigger bit indexes the MsgID 0 status word (proposed successor to ADR-022)](ADR-200-gpio-output-trigger-bit-indexes-the-msgid-0-status-word-supersedes-adr-022.md)** 🆕 *(Accepted)*  
  Supersedes ADR-022. The GPIO output follows one bit of the 16-bit MsgID 0 status word `(MasterStatus << 8) | SlaveStatus`; `GPIOOUTPUTStriggerBit` selects it, range 0-15, slave (boiler) bits 0-7 and master (thermostat) bits 8-15. Guideline-level, no CI gate.

- **[ADR-023: File System Explorer HTTP Architecture](ADR-023-filesystem-explorer-http-api.md)**  
  Browser-based LittleFS file management with streaming upload/download and OTA firmware updates.

- **[ADR-024: Debug Telnet Command Console](ADR-024-debug-telnet-command-console.md)**  
  Interactive telnet-based debug console for real-time diagnostics and hardware testing.

- **[ADR-033: Dallas Sensor Custom Labels and Graph Visualization](ADR-033-dallas-sensor-custom-labels-graph-visualization.md)** 🆕  
  Persistent custom sensor labels (16 chars max) with REST API endpoint, dynamic graph visualization with 16-color palette, and non-blocking inline editor.  
  **Amended by ADR-430** (Accepted 2026-12-30): the names of the Dallas sensors stay in their own file, dallas_labels.ini, not in the settings file.
- **[ADR-430: The names of the Dallas sensors stay in their own file, dallas_labels.ini, not in the settings file (amends ADR-020 and ADR-033)](ADR-430-the-names-of-the-dallas-sensors-stay-in-their-own-file-dallas-labels-ini-not-in-the-settings-file-amends-adr-020-and-adr-033.md)** 🆕 *(Accepted 2026-12-30)*  
  The firmware keeps the names in a file of their own since 2026-02-15; ADR-020 and ADR-033 still say the settings file. No code change (TASK-3887).

- **[ADR-035: RESTful API Compliance Strategy](ADR-035-restful-api-compliance-strategy.md)** 🆕  
  Expand v2 API with RESTful-compliant endpoints: consistent JSON errors, proper status codes, resource naming, and CORS headers.

- **[ADR-039: Real-Time OTGraph Charting Architecture](ADR-039-otgraph-real-time-charting.md)** 🆕  
  5-grid ECharts-based charting module with dynamic Dallas sensor registration, dual-theme palettes, LTTB sampling, and 24h data buffer for real-time OpenTherm monitoring.

- **[ADR-041: Just-In-Time Home Assistant MQTT Discovery](ADR-041-jit-ha-discovery.md)** 🆕  
  JIT discovery emits HA configs only after a real OpenTherm message is observed for the corresponding msgID; reduces broker noise and avoids advertising entities the boiler does not actually report.

### Browser and Client Compatibility

- **[ADR-025: Safari WebSocket Connection Management During Firmware Upload](ADR-025-safari-websocket-connection-management.md)**  
  Proactively closing WebSocket before firmware upload to prevent Safari's connection pool exhaustion from dropping it mid-transfer.

- **[ADR-026: Conditional JavaScript Cache-Busting for Firmware/Filesystem Version Mismatches](ADR-026-conditional-javascript-cache-busting.md)**  
  Smart cache management that enables normal browser caching when versions match but forces JavaScript reload during firmware/filesystem version transitions.

- **[ADR-027: Version Mismatch Warning System in Web UI](ADR-027-version-mismatch-warning-system.md)**  
  Prominent visual warning banner that automatically appears when firmware and filesystem versions don't match to prevent user confusion.

- **[ADR-034: Non-Blocking Modal Dialogs for User Input](ADR-034-non-blocking-modal-dialogs.md)** 🆕  
  Custom HTML/CSS modal dialogs instead of blocking prompt() to maintain real-time data flow.

- **[ADR-152: Coexisting v2 Web UI selected by a device-wide setting](ADR-152-coexisting-v2-web-ui-device-wide-default-setting.md)** *(Superseded by ADR-192)*  
  The full multi-page v2 Web UI redesign (Home with three concepts, Monitor, Settings, connectivity strip) ships **alongside** the classic `index.html` rather than replacing it; a device-wide setting (`settings.ui.bUseV2`) selects which UI is served, so the new design can be field-tested without forcing it on every user. The two asset sets (`v2.html`/`v2.css`/`v2.js` next to `index.html`/`index.js`/`components.css`) coexist on LittleFS. ADR-155 builds the connectivity model inside this v2 UI. Superseded by ADR-192: the 2.0.0 line ships only the v2 UI.

- **[ADR-192: Ship only the v2 web UI on the 2.0.0 line](ADR-192-ship-only-the-v2-web-ui-on-the-2-0-0-line.md)** 🆕 *(Accepted)*  
  Supersedes ADR-152. The classic bundle, the `bUseV2` switch and the classic-only `ui_*` keys are removed; `/`, `/index` and `/index.html` serve `v2.html`, with FSexplorer (own stylesheet) as the fallback when `v2.html` is missing. REST endpoints and WebSocket messages only the classic UI used stay in place. The 12 dropped features are recorded in `docs/history/2026-10-15-retired-classic-web-ui-features.md`. The classic UI's request queue (ADR-184) now lives in `v2.js`.

- **[ADR-193: Keep a bounded 24 h Monitor graph history on the device](ADR-193-keep-a-bounded-24-h-monitor-graph-history-on-the-device.md)** 🆕 *(Accepted)*  
  Every board keeps a static ring of 126 slots of 30 s (1 h, ~1.8 KB internal DRAM, ADR-053); boards with PSRAM instead use one never-freed PSRAM block of 726 slots of 120 s (24 h), a recorded exception to ADR-053. `GET /api/v2/graph/history` serves the newest 120 or 720 slots as integer columnar JSON through the chunked writer with a frozen per-response snapshot. The v2 graph loads it when Monitor > Graph opens and continues live. Dallas sensors are not recorded (TASK-1296).  
  **Amended by ADR-405** (Accepted 2026-12-25): the browser keeps a copy per gateway, the page merges per value, and the gateway stores an empty step during a simulation.
  **Amended by ADR-420** (Accepted 2026-12-26): without a PSRAM ring the small ring of 126 slots is one internal heap block of 2268 bytes, taken at boot and never freed; the static array goes away.

- **[ADR-420: The small graph ring comes from the internal heap at boot, only when there is no PSRAM ring (amends ADR-193 and ADR-053)](ADR-420-the-small-graph-ring-comes-from-the-internal-heap-at-boot-only-when-there-is-no-psram-ring-amends-adr-193-and-adr-053.md)** 🆕 *(Accepted 2026-12-26)*  
  A board with PSRAM no longer carries the unused static ring of 2268 bytes (TASK-3769). Without PSRAM the ring is one heap block taken at boot; when that fails there is no history in that boot.

- **[ADR-245: On boards with PSRAM the Monitor graph history keeps 7 days; a response holds at most 1008 slots and a longer window is thinned (amends ADR-193)](ADR-245-on-boards-with-psram-the-monitor-graph-history-keeps-7-days-a-response-holds-at-most-1008-slots-and-a-longer-window-is-thinned-amends-adr-193.md)** 🆕 *(Accepted, amends ADR-193)*  
  The PSRAM ring grows to 5046 slots of 120 s (7 days, about 70 KB, RAM only). GET /api/v2/graph/history keeps 24 h at full resolution by default; `?hours=` up to 168 serves a longer window thinned to at most 1008 slots (7 days at 10 minutes), because the chunked response re-runs the whole emitter for every TCP window. Boards without PSRAM are unchanged.  
  **Amended by ADR-405** (Accepted 2026-12-25): the periods of 24 hours and 7 days also hold for the store in the browser, and the 7-day button shows when the gateway or that store has more than 24 hours.

- **[ADR-405: The browser keeps the graph history per gateway in IndexedDB, 24 hours fine and 7 days at the step of the gateway (amends ADR-193 and ADR-245)](ADR-405-the-browser-keeps-the-graph-history-per-gateway-in-indexeddb-24-hours-fine-and-7-days-at-the-step-of-the-gateway-amends-adr-193-and-adr-245.md)** 🆕 *(Accepted)*  
  The web page keeps the graph points and the last sensor values in the database of the browser, per gateway: 24 hours in steps of 5 seconds and 7 days in the step of the gateway. It is a copy: the history in the gateway stays the basis, empty values never hide known ones, and settings, passwords and simulated values are not stored. (TASK-3855)

- **[ADR-256: The Monitor graph history stores the SAT target in its own column; a slot grows from 14 to 16 bytes (amends ADR-193 and ADR-245)](ADR-256-the-monitor-graph-history-stores-the-sat-target-in-its-own-column-a-slot-grows-from-14-to-16-bytes-amends-adr-193-and-adr-245.md)** 🆕 *(Proposed, amends ADR-193 and ADR-245)*  
  User Decision (Robert, 2026-11-18, option A): a seventh int16 column `satTarget` holds the SAT target while SAT is enabled, so a slot is 16 bytes (+252 B internal RAM without PSRAM, +10092 B PSRAM). The graph and CSV show it as its own series; a response omits the array when the window has no SAT value, so its body stays byte-identical.

- **[ADR-291: The Monitor graph history stores the room SAT regulates on in its own column; a slot grows from 16 to 18 bytes (amends ADR-256)](ADR-291-the-monitor-graph-history-stores-the-room-sat-regulates-on-in-its-own-column-a-slot-grows-from-16-to-18-bytes-amends-adr-256.md)** 🆕 *(Accepted)*  
  Guideline-level (ADR-080); verified by tests/test_graph_history.py and a web UI test. TASK-3007: the `room` column is the thermostat's MsgID 24, while SAT may regulate on a BLE, multi-area or MQTT room (will_85903 read ~1 C apart). A `satRoom` column (no value while SAT is off or its room is lost) follows ADR-256's satTarget pattern: emitted only when the window has values, both rooms side by side. +2 B/slot: ~10.1 KB PSRAM, 252 B static RAM without PSRAM.

- **[ADR-155: v2 Web UI Connectivity Model — Two-Link OT Bus, MODE Separated from HEALTH, Five-State Vocabulary](ADR-155-v2-webui-connectivity-two-link-ot-bus.md)** 🆕 *(Accepted)*  
  Accepted (2026-06-26), structural (ADR-080: no automated gate). The v2 Web UI models the OT bus as two independent links (thermostat vs boiler) instead of a single `bOnline` flag, renders gateway MODE (gateway/monitor) as a separate blue chip never a green/red health light, and uses one five-state-plus-mode vocabulary (connected/degraded/disconnected/off/unknown) everywhere as colour+icon+text. Firmware `/api/v2/health` gains `thermostatconnected`/`boilerconnected`/`otcommandinterface`/`otgwmode` additively (mirroring `/device/info`); on OT-Direct hardware the UI falls back to `bOnline` for both links since OTDirect does not populate the sub-states. Implemented alpha.268/alpha.274 (TASK-933). Complements ADR-152 (v2 Web UI); REST/UI counterpart to ADR-084 (OT-bus state MQTT topics); depends on ADR-031 (two-MCU).
  **Amendment 2026-12-27, Accepted:** on OT-Direct the boiler link needs `boilerconnected` as well, and a first connection of the live link is "connecting", not a fault (TASK-3914, TASK-3915).

- **[ADR-091: Design-System Class Drift Gated by evaluate.py](ADR-091-design-system-class-drift-gated-by-evaluate-py.md)** 🆕  
  Promotes the design-system class-drift detector into `evaluate.py` so HTML/JS class names emitted without a matching `components.css`/`ds-tokens.css` selector fail the gate (WARN→FAIL, TASK-480).

### OTA and Firmware Updates

- **[ADR-029: Simple XHR-Based OTA Flash (KISS Principle)](ADR-029-simple-xhr-ota-flash.md)** 🆕  
  Simplified firmware flash mechanism using XHR with backend confirmation, eliminating WebSocket complexity and Safari bugs. Reduces code by 68.5% while improving reliability.

- **[ADR-067: SSD1306Ascii Text-Only OLED Library](ADR-067-ssd1306ascii-oled-library.md)** 🆕  
  Use the lighter SSD1306Ascii library for OLED rendering instead of the full Adafruit GFX stack; saves flash and avoids heap allocation. *(Lives here because OLED is bound to the OTA/diagnostics surface; OTGW32-only.)*

- **[ADR-166: Single-app-slot boards: firmware/app OTA is USB-only, filesystem OTA stays on WiFi](ADR-166-single-app-slot-ota-policy.md)** *(Superseded by ADR-191)*  
  On a 4 MB partition table with one app slot, an app-image OTA write targets the running partition and bricks the device (empirically confirmed, TASK-959). Firmware/app OTA is therefore rejected outright on any board with no spare `ota_X`; LittleFS OTA over WiFi is unaffected. The check is dynamic (`hasSpareAppOtaSlot()` compares the running partition against the next update slot), not board-name-based, so it re-enables itself automatically if a future 8 MB module gains an `ota_1`. Enforced at two layers: the backend before any `Update.begin()`, and the `/update` page hiding the firmware form via `app_ota_available`. Superseded by ADR-191: 4MB boards now update firmware over WiFi through a safeboot factory partition.

- **[ADR-191: Update firmware over WiFi on 4MB boards through a safeboot factory partition](ADR-191-update-firmware-over-wifi-on-4mb-boards-through-a-safeboot-factory-partition.md)** 🆕 *(Accepted)*  
  Supersedes ADR-166. The 4MB layout gets a safeboot updater in the factory partition (0x10000, 960K), one app slot ota_0 (0x100000, 2240K) and LittleFS (0x330000, 768K). The main firmware erases otadata and restarts into safeboot, which writes ota_0 and restarts into it; bootloader rollback returns to safeboot when the new image fails early. Units on the old layout need one USB `flash_otgw --migrate`. ADR-298 (Accepted 2026-11-26) moves the app0/LittleFS border by 64K.
  **Amended by ADR-316** (Proposed): app0 2368K, LittleFS 640K (after ADR-298's 2304K/704K).

- **[ADR-240: A web connection that is not ESTABLISHED and holds no payload does not count towards the ADR-188 send cap](ADR-240-a-web-connection-that-is-not-established-and-holds-no-payload-does-not-count-towards-the-adr-188-send-cap.md)** 🆕 *(Accepted, amends ADR-188)*  
  A connection that is not ESTABLISHED counts only while a queued segment carries payload: a closing one with only its zero-length FIN and a half-open one with only its zero-length SYN-ACK no longer count, so a fresh page load is not refused with 503 by connections that hold no payload and no request. ESTABLISHED connections and the cap of 4 stay; ADR-188 stays Accepted apart from this rule (TASK-1947).

- **[ADR-244: A PR= report command passes the SAT simulation gate on the PIC serial path (amends ADR-117)](ADR-244-a-pr-report-command-passes-the-sat-simulation-gate-on-the-pic-serial-path-amends-adr-117.md)** 🆕 *(Accepted, amends ADR-117)*  
  While a simulation is on, `sendPICSerial()` still sends a command that starts with `PR=`: it only makes the PIC print a setting and reaches neither the OpenTherm bus nor the PIC's state. Every other PIC command stays held back by `satSimulationBlocksBusTx()`, and the OT-Direct master path is unchanged, so a boiler-less bench with the SAT simulation on shows the PIC settings again (TASK-1943).
- **[ADR-246: When the reboot log does not fit the filesystem-OTA RTC snapshot, keep its newest whole lines (amends ADR-233)](ADR-246-when-the-reboot-log-does-not-fit-the-filesystem-ota-rtc-snapshot-keep-its-newest-whole-lines-amends-adr-233.md)** 🆕 *(Accepted, amends ADR-233)*  
  When `reboot_log.txt` does not fit the free part of the RTC snapshot during a filesystem OTA, `fsOtaRtcFill()` keeps the longest prefix that ends with a CRLF: the log is newest-first, so those are its newest whole lines, never a partial line. `settings.ini` and the counter keep their ADR-233 place and rule (whole or not at all) (TASK-1931).

- **[ADR-239: The main firmware keeps its RTC_NOINIT records out of the first 32 bytes of RTC slow memory, which the safeboot updater owns](ADR-239-the-main-firmware-keeps-its-rtc-noinit-records-out-of-the-first-32-bytes-of-rtc-slow-memory-which-the-safeboot-updater-owns.md)** 🆕 *(Proposed, binding: gate scripts/check_rtc_layout.py in build.py)*  
  The safeboot bootloader load writes 0x20 B at 0x50000200 on every pass (an app OTA). A 32 B guard holds that range, every other RTC_NOINIT record starts at 0x50000220 or higher, and build.py checks the real ELF. Every record rejects the old layout's bytes on the first boot after the update (TASK-1918). Since TASK-3848 all records are one struct with fixed places, compared with the last public release at every build.

- **[ADR-233: Keep settings.ini, the reboot counter and the reboot log in an RTC snapshot during a filesystem OTA](ADR-233-keep-settings-ini-the-reboot-counter-and-the-reboot-log-in-an-rtc-snapshot-during-a-filesystem-ota.md)** 🆕 *(Proposed)*  
  A reset during a filesystem OTA used to boot on the image's default settings.ini with the counter lost. The three files go into an RTC_NOINIT snapshot above 0x50000220 (the safeboot updater overwrites the 32 B below it), armed at the first chunk and restored at the next boot (TASK-1774). Not protected: a power cut.

- **[ADR-262: The web UI checks the GitHub releases API from the browser for a newer firmware; the gateway makes no outbound request; off by default with a one-time question](ADR-262-the-web-ui-checks-the-github-releases-api-from-the-browser-for-a-newer-firmware-the-gateway-makes-no-outbound-request-off-by-default-with-a-one-time-question.md)** 🆕 *(Accepted)*
  Guideline-level (ADR-080) with test gates (`tests/webui/update-check-github.test.mjs`, `tests/test_update_check_settings.py`). Robert: option B, browser as data source, default off with a one-time question (TASK-2023). The browser asks `api.github.com/.../releases` with no cookies and no referrer, at most every 6 h, filtered to the running major version; a beta build sees betas, a stable build only stable releases unless `updatecheckbeta`; ADR-003 stays intact.
  **Amended by ADR-318**: the `Origin` header still carries the gateway's LAN address to GitHub; `no-referrer` drops only the `Referer` (bench capture 2026-12-03).
- **[ADR-318: The web UI may call two named third-party HTTPS services from the user's browser to set the location; the gateway makes no call itself](ADR-318-the-web-ui-may-call-two-named-third-party-https-services-from-the-user-s-browser-to-set-the-location-the-gateway-makes-no-call-itself.md)** (Accepted, 2026-12-04)
  Accepted 2026-12-04 by Robert (DM 1578297959026790413, "A"). GeoJS (automatic, without a click, while the location is 0,0) and Open-Meteo geocoding (on the user's search) from the browser, no cookies, no referrer, nothing cached; the gateway stays HTTP-only. Opt-out stored as `ui_locationoptout` (`settings.ui.bLocationOptOut`). Open-Meteo attribution required (TASK-3249); Robert: no permission request, he complies with the terms.
  **Amended by ADR-321**: the browser may also fetch release files and a manifest from the repository's GitHub Pages site; the gateway still makes no request.
  **Amended by ADR-327**: browser geolocation is allowed on a secure page only, rounded to 2 decimals, with no third service and no gateway call.
  **Amended by ADR-345** (Accepted 2026-12-18): the gateway keeps a location at 4 decimals in settings.ini; the web UI still sends 2 decimals (Decision 5 and its Must line stay for the web UI).
  **Amended by ADR-346** (Accepted 2026-12-18): while the opt-out is set every place write is ignored; only an explicit `ui_locationoptout=false` ends it (Decision 6).
  **Amended by ADR-401** (Accepted 2026-12-24): the page may call one more named address, the collection point, for the registration.
  **Amended by ADR-414** (Accepted 2026-12-26): the location dialog also proposes the time zone, from the same two services or from the browser, and the gateway keeps the zone that the user chose (Decision, point 5 and the Must line on storing).

- **[ADR-414: The location dialog also proposes the time zone and the gateway keeps the one the user chose (amends ADR-318)](ADR-414-the-location-dialog-also-proposes-the-time-zone-and-the-gateway-keeps-the-one-the-user-chose-amends-adr-318.md)** 🆕 *(Accepted 2026-12-26)*  
  Guideline-level (ADR-080). Ordered by Robert on 2026-12-26. The zone comes with the answer that the page already gets; no new service and no call by the gateway. The user confirms; the gateway refuses a zone name it does not know (TASK-3883).
- **[ADR-327: Browser geolocation may set the location only on a secure page, rounded to 2 decimals, with no third service and no gateway call (amends ADR-318)](ADR-327-browser-geolocation-may-set-the-location-only-on-a-secure-page-rounded-to-2-decimals-with-no-third-service-and-no-gateway-call-amends-adr-318.md)** (Accepted 2026-12-06)
  Proposed 2026-12-05 by otgw-architect (TASK-3284 review, finding B). ADR-318 calls browser geolocation a rejected alternative because plain HTTP blocks it; the location dialog (7db1bc9ab) offers it only when `satGeoUsable()` holds, through `locCheck()`. Accepted by Robert, interactive 2026-12-06 17:10.

### OTGW32 and Dual Platform

- **[ADR-063: OTGW32 Hardware Support — Dual Build Targets with Runtime Feature Detection](ADR-063-otgw32-hardware-support.md)** 🆕  
  Dual build targets (ESP8266 and ESP32) with runtime detection of hardware capabilities (W5500 Ethernet, OLED, BLE) so a single firmware binary boots correctly on both platforms.

- **[ADR-064: OT-Direct Operating Mode Architecture](ADR-064-ot-direct-operating-mode-architecture.md)** 🆕  
  ESP32 GPIO-direct OpenTherm bus communication using the Phunkafizer OT library; bypasses the PIC controller entirely for boards without an OTGW PIC.  
  **Amended by ADR-376** (Accepted 2026-12-23): the switch from master to gateway mode at the first thermostat frame goes through `applyOTDirectMode()` and is not stored, as boot detection already does.

- **[ADR-068: OT-Direct Schedule Tuning Constants](ADR-068-ot-direct-schedule-tuning-constants.md)** 🆕  
  Calibrated polling intervals and burst rules for OT-Direct mode, mirroring the PIC-driven cadence so consumer code (MQTT, WebSocket) sees the same shape regardless of underlying transport.
  **Amended by ADR-378** (Accepted 2026-12-23): MsgID 0 every 2 s instead of 800 ms, and the command queue takes fair turns instead of a fixed priority and drain time.

- **[ADR-378: OT-Direct as master sends about one frame per second, in fair turns with longer intervals (amends ADR-068)](ADR-378-ot-direct-as-master-sends-about-one-frame-per-second-in-fair-turns-with-longer-intervals-amends-adr-068.md)** 🆕  
  Guideline-level (ADR-080). One own frame per 1000 ms, without a measurement beforehand; a stored 100 ms is replaced once; entries take turns by how overdue they are; status every 2 s, slow values every 10 minutes.  
  **Amended by ADR-440** (Accepted 2027-01-02): the rows of MsgID 3, 127, 93, 94 and 95 leave the poll table; intervals, queue and the order of turns do not change.

- **[ADR-087: Frame Bridge Pattern: Raw OT Frames to PIC-Format Text](ADR-087-frame-bridge-pattern.md)** 🆕  
  In OT-Direct mode, raw OT frames are bridged into the same text format the PIC emits, so downstream parsing logic in `processOT()` and beyond stays unchanged. Renumbered from earlier ADR-065 to resolve duplicate numbering.

- **[ADR-072: SAT Platform Compatibility Layer — ESP8266 vs OTGW32](ADR-072-sat-platform-compatibility-layer.md)** 🆕  
  ESP8266 vs OTGW32 differences are encapsulated in the SAT subsystem so the controller code stays platform-neutral; drives buffer sizing, peripheral availability, and timing parameters per platform.

- **[ADR-115: Per-Board Numeric Constants and Typedefs Live in boards.h](ADR-115-per-board-constants-in-boards-h.md)** 🆕  
  Amends ADR-061's home-assignment: per-board compile-time numeric tuning constants (buffer/ring sizes, heap floors, timing windows) and the typedefs whose width depends on them live in `boards.h`, not `platform_*.h` and not inline behind raw `#if defined(ESP8266)`. Dividing line: `platform_*.h` = behaviour, `boards.h` = capacity. Documents the TASK-743 Tier 3a choice.

- **[ADR-125: Combo ESP32-S3 Board: One Binary, Runtime PIC/OTDirect Selection](ADR-125-combo-esp32-pic-otdirect-board-boot-detection.md)**  
  **Superseded by ADR-126** (2026-06-10); design revived by ADR-127 (2026-06-12). Original combo board class with PIC-probe-first boot detection persisted to `settings.iBoardMode`; withdrawn after field failures that ADR-127 later root-caused to a pin-plumbing bug.

- **[ADR-126: Fixed esp32-classic Build Supersedes Combo Runtime Detection](ADR-126-fixed-esp32-classic-build-supersedes-combo-runtime-detection.md)**  
  **Superseded by ADR-127** (2026-06-12). Dropped runtime detection for three fixed compile-time builds; established the field-verified Classic-on-S3 pin map (`BOARD_NODOSHOP_ESP32_CLASSIC`) and the WiFi-portal-first boot order, both retained by ADR-127.

- **[ADR-127: Combo ESP32-S3 Single Binary Revived: Runtime PIC/OTDirect Boot Detection](ADR-127-combo-esp32-s3-single-binary-revived-runtime-boot-detection.md)** 🆕  
  Accepted (2026-06-12). **Supersedes ADR-126**, revives the ADR-125 design with all four field objections root-caused and fixed (portal-first boot order, OTGWSerial constructor pin fix TASK-862/bug-119, dual-path 0x26+TWDT watchdog, bounded runtime indirection). Transitional fourth build target `esp32-combo`; fixed S3 targets remain until field validation. Amends ADR-113 §1 (runtime `hardware_type` slug on the combo class only). Guideline-level per ADR-080.  
  **Amended by ADR-389**

- **[ADR-158: Combo board: add the LOLIN S3 Mini Pro as a third boot-detected Classic variant](ADR-158-combo-s3-mini-pro-classic-variant-boot-detection.md)** 🆕 *(Accepted)*  
  Accepted (2026-06-29). Adds the LOLIN S3 Mini Pro as a third boot-detected Classic variant on the combo board. Amends ADR-127; field verification on real hardware pending.  
  **Amended by ADR-389**

- **[ADR-160: Combo board: AUTO hardware detection re-probes every boot and never persists its verdict](ADR-160-combo-auto-board-detect-per-boot-no-persist.md)** *(Superseded by ADR-164)*  
  Superseded by ADR-164. Combo-board AUTO detection was specified to re-probe every boot and never persist its verdict; that never-persist rule was reverted to persist-once in shipped code (see ADR-164). Amends ADR-127.

- **[ADR-164: Combo AUTO board detection persists its PIC verdict once (supersedes ADR-160)](ADR-164-combo-auto-board-detect-persist-once-supersedes-adr160.md)** 🆕 *(Superseded)*  
  Superseded by ADR-201. Accepted (2026-07-04). Combo AUTO detection persists its PIC verdict once (with a 3x `detectPIC` retry) instead of re-probing every boot; supersedes ADR-160's never-persist rule after it hung boot on-device and was reverted to persist-once. Related to ADR-126, ADR-127, ADR-158.

- **[ADR-201: Combo board detection persists only a positive PIC verdict and re-probes every boot (supersedes ADR-164)](ADR-201-combo-board-detection-persists-only-a-positive-pic-verdict-and-re-probes-every-boot-supersedes-adr-164.md)** 🆕 *(Accepted)*  
  Supersedes ADR-164. On the combo board only a found PIC is persisted (Classic); a miss runs OT-Direct for that boot only and is never written to `iBoardMode`, so every boot that is not a persisted Classic board probes again. Forced OT-Direct still probes once as a recovery check.  
  **Amended by ADR-389**
- **[ADR-389: The image leaves out the error lines of the Arduino core and prints its own board lines directly (amends ADR-127, ADR-158 and ADR-201)](ADR-389-the-image-leaves-out-the-error-lines-of-the-arduino-core-and-prints-its-own-board-lines-directly-amends-adr-127-adr-158-and-adr-201.md)** 🆕 *(Accepted)*  
  `CORE_DEBUG_LEVEL=0`; the board detection line goes to USB with `esp_rom_printf()` instead of `log_e`.

- **[ADR-113: Hardware-Type as Codepath-Selection Contract](ADR-113-hardware-type-codepath-selection-contract.md)** 🆕  
  Guideline-level (ADR-080). `hardware_type` selects code paths (deprecating `picavailable`); amended by ADR-125 so the combo board resolves it at boot detection (runtime).

- **[ADR-114: OLED Runtime Detection Decoupled from the Board Flag](ADR-114-oled-runtime-detection-decoupled-from-board-flag.md)** 🆕  
  Guideline-level (ADR-080). Removes the `HAS_OLED_CAPABLE` compile gate around the OLED path in favour of a runtime I2C probe, so one binary drives boards with or without an OLED.

- **[ADR-120: Platform Abstraction Headers Promoted to the src/libraries/Platform Library](ADR-120-platform-abstraction-promoted-to-library.md)** 🆕  
  Moves the `platform*.h` abstraction headers into a dedicated `src/libraries/Platform` library; extends ADR-061/ADR-115's abstraction-file organization.

- **[ADR-170: Unconditional Daily Drip Republish Replaces the Automatic Discovery-Verify Readback](ADR-170-daily-drip-republish-replaces-discovery-verify-readback.md)** 🆕 *(Accepted)*  
  Port of 1.x ADR-087 (TASK-1037). Removes ADR-062's automatic wildcard-subscribe readback: a count comparison cannot distinguish "the broker lacks this config" from "the broker did not deliver it in our window", and on the 1.x line a partial read (26 of 124) was misread as 98 missing and drove a republish loop that killed a device in 82 minutes. The daily trigger now performs a heap-gated `markAllMQTTConfigPending()` drip republish; the manual verify endpoint is retained. The heap precondition delegates to the drip's own restore predicate rather than porting 1.x's ESP8266-shaped `>= 8000` literal. Note the 1.x failure is **not** known to reproduce here (espMqttClient, chunk-aware inbound, no hourly retry) — see "Evidence limitations". Gated by `check_discovery_autoheal_shape`.

- **[ADR-171: Boot and Republish Discovery Queues Share One Non-OT ID Set](ADR-171-non-ot-discovery-single-source.md)** 🆕 *(Accepted)*  
  2.0.0-only. `publishNonOTDiscoveryConfigs()` and `markAllMQTTConfigPending()` had drifted: seven never-bus-seen faux IDs (243/245/251/252/253/254/255) were missing from the boot path, so SAT, OTDirect flame metrics and the S0 counters never announced to Home Assistant on a clean boot — only after a settings save or manual republish, which is why it went unnoticed. Both entry points now delegate to one `queueNonOTDiscoveryIds()` helper. Gated by `check_non_ot_discovery_single_source`.

- **[ADR-172: Rate-Limit the UI-Polled REST Endpoints with RFC 9457 429 Responses](ADR-172-rate-limit-ui-polled-rest-endpoints.md)** 🆕 *(Accepted)*  
  Port of 1.x ADR-086 (TASK-1037), correcting two defects found by adversarial review of 1.7.2-beta.4: the `telegraf` alias served identical bytes uncapped, and two dashboards phase-locked so the same client was refused every cycle. Adds a per-endpoint global budget checked before handler dispatch, with aliases sharing one budget id and GCRA burst 2 (so telegraf is limited without being starved at ~75%). `retry_after` is repeated in the problem body because `Retry-After` is not CORS-safelisted. 503 (device-wide) stays ordered before and semantically distinct from 429 (endpoint quota). Gated by `check_api_rate_limit_alias_coverage` and `check_poll_window_coupling`.

- **[ADR-242: OT-Direct state has one writer: commands from other tasks run on the loop task through an ordered text ring](ADR-242-ot-direct-state-has-one-writer-commands-from-other-tasks-run-on-the-loop-task-through-an-ordered-text-ring.md)** 🆕 *(Proposed)*  
  A REST `GW=R` ran `resetTransientState()` on async_tcp next to `loopOTDirect()`, and a `CS=` right after it was wiped by the late reset (TASK-1761). Commands from another task go into a text ring (7 commands) in arrival order and run on the loop task between frames, never while a frame is in flight; a loop-task caller drains the ring first and keeps SAT's synchronous result; a full ring is Dropped and REST answers 503. Gate: `tests/test_otd_loop_task_commands.py`.

- **[ADR-290: Opt-in cloud telemetry from the gateway: outbound TLS to a self-hosted collection point, one compressed record a minute, bridge commands included](ADR-290-opt-in-cloud-telemetry-from-the-gateway.md)** 🆕 *(Accepted)*  
  Research PoC only (`esp32-combo-tlsdyn`, `HAS_REMOTE_TELEMETRY`, branch `research/cloud-recording`). An opt-in gateway enrolls itself and sends one LZ-coded, CRC-checked record a minute (OT frames, SATTICK, debug, events) over outbound TLS (esp-tls, session tickets, dynamic mbedTLS buffers) to a self-hosted PocketBase; 30-day retention, a 403 `otgw-blocked` reply turns the opt-in off, a central telemetry mode per gateway. Records port 25238 bridge commands inbound for this recorder only (narrows ADR-213's exclusion). Guideline-level per ADR-080; host-tested, bench pending.

- **[ADR-302: Remote telemetry in the normal build: what is collected and never collected, consent with a version, 30-day retention, deletion on request, the collection point and the PSRAM gate](ADR-302-remote-telemetry-in-the-normal-build-what-is-collected-and-never-collected-consent-with-a-version-30-day-retention-deletion-on-request-the-collection-point-and-the-psram-gate.md)** 🆕 *(Accepted 2026-11-27, Robert, DM 1575968703076376777)*  
  Carries the ADR-290 data contract into the normal build for the experimental, opt-in, PSRAM-only feature Robert ordered into the next beta: a reviewed field list, a never-collected list (no IP, MAC, SSID, BSSID, names, e-mail, credentials; location rounded to 0.1 degree), a consent text with `consent_ver`, 30-day retention on the self-hosted PocketBase, deletion by telemetry ID within 7 days. Builds on ADR-218, ADR-263, ADR-268 and ADR-299.
  **Amended by ADR-315** (Accepted 2026-12-11): decision 7's "no ring" means the upload buffer; the local heap ring of ADR-268 stays. Amended by ADR-326: the answer to a port 25238 bridge command stays recorded as a named residual until the debug-text whitelist (decision 8). Amended by ADR-328 (Accepted 2026-12-06): rows the dashboard derives from uploads and copies of `pb_data` fall under the 30-day retention and the 7-day deletion, enforced in PocketBase (decisions 4 and 5).
  **Amended by ADR-367** (Accepted 2026-12-23): decision 8 has a named residual on OT-Direct, debug lines with letters and numbers of a port 25238 command.
  **Amended by ADR-401** (Accepted 2026-12-24): the registration is a separate message that is on unless the user switches it off, also after a No to telemetry; it uses the same ID and does not fall under the 30 days. Removal is asked in a private message on Discord, for recordings too.  
  **Amended by ADR-442** (Accepted 2027-01-02): a new telemetry ID also clears the boiler and thermostat that the user filled in for the registration.  
  **Amended by ADR-440** (Accepted 2027-01-02): decision 3, the serial number of the boiler is a second identity next to the telemetry ID, and it goes along only after a yes to version 2 of the consent text.
- **[ADR-401: The web page registers a gateway at the collection point once and after every firmware change, on unless the user switches it off (amends ADR-302, ADR-318, ADR-337 and ADR-362)](ADR-401-the-web-page-registers-a-gateway-at-the-collection-point-once-and-after-every-firmware-change-on-unless-the-user-switches-it-off-amends-adr-302-adr-318-adr-337-and-adr-362.md)** *(Accepted 2026-12-24)*
  The browser sends eight values (version, rounded location, board, memory, chip, connection, wired option, telemetry consent) and the telemetry ID. No question for consent (Robert, 2026-12-24); skipping the step switches it off. Remote telemetry itself stays opt-in. A registration stays until 24 months after the last report. A user asks for removal in a private message on Discord.
  **Amended by ADR-407** (Accepted 2026-12-25): after a failed attempt the open page tries again every 5 minutes.
  **Amended by ADR-429** (Accepted 2026-12-27): while remote telemetry is on, the browser always registers the gateway.  
  **Amended by ADR-431** (Accepted 2026-12-30): the dialog opens by itself, with a green and a grey button, until there is an answer; answers from before 2.0.2 no longer count, and the registrations from before 2.0.2 are removed once.  
  **Amended by ADR-442** (Accepted 2027-01-02): four optional fields, the boiler and thermostat that the user fills in, go along, and the "Send" button also gives a report. The step or card is not shown again for these fields.
- **[ADR-429: A gateway with remote telemetry on is always registered by the browser, and the registration goes first (amends ADR-401)](ADR-429-a-gateway-with-remote-telemetry-on-is-always-registered-by-the-browser-and-the-registration-goes-first-amends-adr-401.md)** 🆕 *(Accepted 2026-12-27)*  
  Turning telemetry on registers first. A gateway that had it on registers at the next visit to the page, also after an earlier no, and the page says so once. The registration switch is locked meanwhile (TASK-3913).
- **[ADR-431: The registration dialog opens by itself until the user has pressed yes or no on that gateway, and nothing is sent before a yes (amends ADR-401)](ADR-431-the-registration-dialog-opens-by-itself-until-the-user-has-pressed-yes-or-no-on-that-gateway-and-nothing-is-sent-before-a-yes-amends-adr-401.md)** 🆕 *(Accepted 2026-12-30)*  
  Green stores yes and registers, grey stores no; closing the dialog stores and sends nothing, and it opens again in the next browser session (TASK-3942, TASK-3955).  
  **Amended by ADR-442** (Accepted 2027-01-02): the dialog does not come again for the boiler and thermostat that the user fills in and sends.
- **[ADR-437: Every registration has a removal date: 1 February 2027 for those from before 2.0.2, and 24 months after the report for the others (amends ADR-401 and ADR-431)](ADR-437-every-registration-has-a-removal-date-1-february-2027-for-those-from-before-2-0-2-and-24-months-after-the-report-for-the-others-amends-adr-401-and-adr-431.md)** 🆕 *(Accepted 2026-12-30)*  
  Guideline-level (ADR-080). For TASK-3963. Replaces the removal at once of ADR-431 point 9. The server sets the dates, a later registration updates them, and a daily check in PocketBase removes what has expired. A gateway counts again after a registration from 2.0.2 or later. Remote telemetry does not change.
- **[ADR-442: The registration also takes the boiler and thermostat that the user fills in and sends (amends ADR-401, ADR-415 and ADR-431)](ADR-442-the-registration-also-takes-the-boiler-and-thermostat-that-the-user-fills-in-and-sends-amends-adr-401-adr-415-and-adr-431.md)** 🆕 *(Accepted 2027-01-02)*  
  Guideline-level (ADR-080). For TASK-4081 and TASK-4082. Four optional fields, sent only with the Send button on a card in Settings, on every board and only with the registration on. Measured codes are not part of it.
- **[ADR-443: The registration also takes the measured codes of boiler and thermostat when the user presses Send (amends ADR-401, ADR-431 and ADR-442)](ADR-443-the-registration-also-takes-the-measured-codes-of-boiler-and-thermostat-when-the-user-presses-send-amends-adr-401-adr-431-and-adr-442.md)** 🆕 *(Proposed 2027-01-02)*  
  Guideline-level (ADR-080). For TASK-4081 and TASK-4082. Member ID and product code go along only for a device that the user filled something in for, and only after the press on Send.
- **[ADR-407: The web page tries a failed registration again every 5 minutes while it is open (amends ADR-401)](ADR-407-the-web-page-tries-a-failed-registration-again-every-5-minutes-while-it-is-open-amends-adr-401.md)** 🆕 *(Accepted 2026-12-25)*  
  After a failure the open page tries again every 5 minutes, until the server accepts the report or sharing is off. It reads the gateway again before every attempt, and it never repeats a report that was accepted.
  **Amended by ADR-415** (Accepted 2026-12-26): the waits are 1, 3, 5, 10 and then 15 minutes instead of 5 each time, and the browser remembers an accepted report, with the ID and the version, before the gateway stores it.

- **[ADR-415: A failed registration is tried again with growing waits, and the browser remembers an accepted one (amends ADR-407)](ADR-415-a-failed-registration-is-tried-again-with-growing-waits-and-the-browser-remembers-an-accepted-one-amends-adr-407.md)** 🆕 *(Accepted 2026-12-26)*  
  Guideline-level (ADR-080). On a request of Robert of 2026-12-26. Nothing is stored before the server accepted the report. When the gateway did not store it, the browser entry prevents a second report (TASK-3870).  
  **Amended by ADR-442** (Accepted 2027-01-02): the browser remembers an accepted report with the ID, the version and a number that each press on "Send" raises, and the gateway stores the version only when that number is the current one.

- **[ADR-173: Client Poll Pacing, Locally-Ticked Device Clock, and 429 Pause in the v2 Web UI](ADR-173-client-poll-pacing-local-clock-429-rephase.md)** 🆕 *(Accepted)*  
  Rewritten for the v2-only UI (ADR-192). `v2.js` names its poll periods (`OTMON_POLL_MS` 2 s, `DEVTIME_POLL_MS` 10 s) so `check_poll_window_coupling` can pair them with the firmware windows, polls otmonitor only while Monitor > Values is open or the PIC is in PS=1 mode, and routes every caller through one fetcher with an in-flight guard. A 429 pauses all callers for the `retry_after` read from the problem body (3 s fallback). The device clock ticks locally.

- **[ADR-440: OT-Direct reads the boiler identity outside its poll table and shows brand, version and serial number as text (amends ADR-224, ADR-302, ADR-358, ADR-378, ADR-383 and ADR-422)](ADR-440-ot-direct-reads-the-boiler-identity-outside-its-poll-table-and-shows-brand-version-and-serial-number-as-text-amends-adr-224-adr-302-adr-358-adr-378-adr-383-and-adr-422.md)** 🆕 *(Accepted 2027-01-02)*  
  Guideline-level (ADR-080). For TASK-4071, plan approved by Robert on 2027-01-02. MsgID 3, 127, 93, 94 and 95 leave the 10-minute poll table. One own read asks them after a start: 3 at once, the others after 15 minutes of listening, with a start within 30 minutes. 3 and 127 are asked until two answers are equal and again once a day. Brand, version and serial number are shown as text on every output, and say "Unknown, not seen" until then. The serial number goes into remote telemetry with version 2 of the consent text, so everybody who said yes is asked once more (Robert, 2027-01-02). The six raw number sensors stay next to the three texts.

- **[ADR-441: Graph history stores the raw signed modulation (-100..126), with -128 meaning no value (amends ADR-193)](ADR-441-graph-history-stores-the-raw-signed-modulation-with-128-meaning-no-value-amends-adr-193.md)** 🆕 *(Accepted)*  
  For TASK-4074. Graph history stores the raw signed modulation (-100..126; -127..127 as received) as int8_t with -128 meaning no value instead of the uint8_t 0..100 clamp with 255; the 18-byte slot stays; the REST graph history emits the raw value while the web UI draws within the chart.

### SAT Subsystem

- **[ADR-169: PSRAM-Aware BLE Default with a No-PSRAM Instability-Consent Gate](ADR-169-psram-aware-ble-default-with-no-psram-consent-gate.md)** 🆕 *(Accepted)*  
  Proposed. Documents the code-only decision from TASK-995 (commit 2f3bd23d3): BLE runs by default only where `psramFound()` is true; on no-PSRAM boards (OTGW32) it stays dormant behind a persisted user-consent flag (`bBleRiskAck`) that acknowledges the internal-DRAM-headroom instability risk. `psramFound()` is the single runtime discriminator across one combined firmware image (`-DBOARD_HAS_PSRAM` global). Memory-headroom policy tied to the ADR-147 / ADR-149 concurrent web-serve budget; enforced by a declarative `require_pattern` on the `bleActive()` gate. Related to ADR-092, ADR-126, ADR-161; TASK-988 validates the PSRAM assumption before acceptance.

- **[ADR-085: SAT (Smart Autotune Thermostat) Integration](ADR-085-sat-smart-autotune-thermostat-integration.md)** 🆕  
  Top-level decision to fold SAT into the firmware as an optional, opt-in controller (renumbered from earlier ADR-062 to resolve duplicate numbering, content unchanged).

- **[ADR-069: SAT PID v3 Controller Implementation](ADR-069-sat-pid-v3-implementation.md)** 🆕 *(Superseded)*  
  Superseded by ADR-197. Centralised PID controller implementation for the Smart Autotune Thermostat with anti-windup and adaptive-gain support.

- **[ADR-197: SAT PID v3 controller (proposed successor to ADR-069)](ADR-197-sat-pid-v3-controller-supersedes-adr-069.md)** 🆕 *(Accepted)*  
  Supersedes ADR-069. The SAT PID follows thermo-nova `pid.py` at `7beaaf5` term by term (entry 28) in `SATpid.ino`: output = curve + P + I + D, automatic gains from the curve value, and Sergeant D's recorded deviations (such as rounding every value to 3 decimals) with their implementing tasks. Guideline-level, no CI gate. Decision 3 (integral set to 0 outside the deadband) is amended by ADR-259: halved once on leaving the band, then held.
  **Amended by ADR-408** (Accepted 2026-12-25): gains, rounding, and the restore waits for the clock.

- **[ADR-070: SAT Memory Allocation Strategy](ADR-070-sat-memory-allocation-strategy.md)** 🆕  
  File-static buffers for SAT working state with ring-buffer sizing tuned per platform (smaller on ESP8266, expanded on ESP32) to fit the heap envelope on each target.

- **[ADR-071: SAT Heating Curve Algorithm](ADR-071-sat-heating-curve-algorithm.md)** 🆕 *(Superseded)*  
  Superseded by ADR-198. Adaptive heating-curve advisor (INCREASE/DECREASE/HOLD) driving setpoint adjustments based on outdoor and indoor data with stalled-ignition adaptation.

- **[ADR-198: SAT heating curve (proposed successor to ADR-071)](ADR-198-sat-heating-curve-supersedes-adr-071.md)** 🆕 *(Accepted)*  
  Supersedes ADR-071. SAT keeps thermo-nova's convex heating curve with one user coefficient (default 2.0) and a base offset chosen by the heating system alone; the firmware's known differences from thermo-nova are recorded as differences, not as an exact port. Guideline-level, no CI gate.
  **Amended by ADR-408** (Accepted 2026-12-25): point 6, the coefficient no longer counts in Kp.

- **[ADR-073: SAT MQTT Topic Structure](ADR-073-sat-mqtt-topic-structure.md)** 🆕  
  Topic layout for SAT inputs (room sensor, humidity), outputs (computed setpoint, mode), and configuration; integrates with the broader OT-bus topic strategy in ADR-084.

- **[ADR-076: SAT OPV (Optimal Valve Position) Calibration](ADR-076-sat-opv-calibration.md)** 🆕  
  Calibration procedure that determines the optimal valve position by observing flow and temperature response; persisted to LittleFS for cross-boot retention.

- **[ADR-150: SAT Per-Heating-System COLD_SETPOINT (Active Boiler-Off Cutoff on Low Demand)](ADR-150-sat-per-heating-system-cold-setpoint-boiler-off-cutoff.md)** 🆕  
  *Accepted.* When SAT is the active controller and the requested setpoint falls below a per-heating-system cutoff (radiators 28.2C, underfloor 21C), SAT commands the boiler off (CS=10, CH=0, MM=100) and gates the PWM auto-switch and flame-off hold. Departs from the prior pure-pass-through stance while SAT is enabled; the SAT-disabled handover (CS=0 to thermostat) is unchanged. Supersedes the deliberate-omission code comment; ports thermo-nova `heating_control.py`.

- **[ADR-153: SAT BLE Adds Plaintext Xiaomi MiBeacon (0xFE95); Encrypted Deferred to a Gated Phase 2](ADR-153-sat-ble-mibeacon-plaintext-defer-encrypted.md)** 🆕  
  Accepted (TASK-930). The SAT BLE roster (`SATble.ino`) gains a third advertisement decoder for plaintext Xiaomi MiBeacon (`0xFE95`) alongside the existing ATC `0x181A` and BTHome `0xFCD2` paths, so stock Mijia/LYWSD03MMC sensors are ingested without a custom firmware flash. Encrypted MiBeacon (which needs a new mbedtls dependency plus per-sensor secret storage) is explicitly deferred to a gated Phase 2 (ADR-154).

- **[ADR-154: Encrypted Xiaomi MiBeacon (v4/v5) via mbedtls AES-CCM with Per-Roster-Slot Bindkey Secret Storage](ADR-154-mibeacon-encrypted-aesccm-per-slot-bindkey.md)** 🆕 *(Phase 2 of ADR-153)*  
  Accepted (TASK-930 Phase 2). Decrypts encrypted MiBeacon v4/v5 frames using mbedtls AES-CCM with a per-roster-slot bindkey stored as a device secret, so stock LYWSD03MMC sensors at default (encrypted) settings are decoded. Adds the mbedtls dependency and the per-slot secret storage that ADR-153 deferred; the plaintext path stays the fallback.

- **[ADR-151: BLE Name Capture Stays on the Passive-Continuous Scan (Active-Scan Burst Rejected)](ADR-151-ble-hybrid-passive-continuous-with-on-demand-active-burst.md)** 🆕 *(Accepted)*  
  Accepted, guideline-level (ADR-080). BLE name capture stays on the passive-continuous scan; an on-demand active-scan burst was evaluated and rejected as a runtime radio characteristic, not a code gate.

- **[ADR-161: Dedicated REST Endpoint for the SAT BLE Sensor Roster with a Write-Only Per-Slot Secret](ADR-161-ble-roster-rest-endpoint-write-only-secret.md)** 🆕 *(Accepted)*  
  Proposed, guideline-level (ADR-080). Dedicated REST endpoint for the SAT BLE sensor roster with a write-only per-slot secret; establishes the indexed-collection endpoint and write-only-secret contract patterns.

- **[ADR-162: Sanctioned SAT Force-Boiler Test Hook in Production Firmware](ADR-162-sat-force-boiler-test-hook.md)** 🆕 *(Accepted)*  
  Proposed. A sanctioned SAT force-boiler test hook shipped in production firmware for bench/emulator validation (option A from the SAT sim options analysis).

- **[ADR-092: Adopt NimBLE-Arduino over Bluedroid for SAT BLE Scanner](ADR-092-adopt-nimble-arduino-over-bluedroid-for-sat-ble-scanner.md)** 🆕  
  Switches the SAT BLE temperature-sensor scanner from the Bluedroid-based Arduino BLE library to NimBLE-Arduino, saving roughly 400 KB of flash on the ESP32-S3.

- **[ADR-110: SAT PV-Surplus Setpoint Boost](ADR-110-sat-pv-surplus-setpoint-boost.md)** 🆕  
  Adds a solar-PV-surplus setpoint boost to the SAT controller (TASK-640).

- **[ADR-396: The solar surplus has its own time limit and an external room temperature is valid for 5 minutes](ADR-396-the-solar-surplus-has-its-own-time-limit-and-an-external-room-temperature-is-valid-for-5-minutes-amends-adr-110.md)** 🆕 *(Accepted; amends ADR-110)*  
  A room temperature over MQTT or REST ends after 5 minutes without a new value; the solar surplus keeps 6 hours in its own setting. A stored 21600 becomes 300 once.

- **[ADR-398: The page gets the room temperature of the frost guard, and a user CS= below 8 is answered within 5 seconds (amends ADR-379)](ADR-398-the-page-gets-the-room-temperature-of-the-frost-guard-and-a-user-cs-below-8-is-answered-within-5-seconds-amends-adr-379.md)** 🆕 *(Accepted 2026-12-24, amends ADR-379)*  
  Two read-only fields next to `frost_guard_state`; `ready` or `no_room_temp` while a thermostat asks for heat; a user CS= below 8, also CS=0, is answered at most once per 5 s; a room temperature of exactly 0.0 from the thermostat is ignored.

- **[ADR-111: SAT MQTT Publish — On-Change + Jittered Heartbeat](ADR-111-sat-mqtt-publish-on-change-and-jittered-heartbeat.md)** 🆕  
  Replaces unconditional per-cycle publishing of the ~74 `sat/*` topics with change-detection plus a jittered heartbeat to cut MQTT chatter.
  **Amended by ADR-384** (Accepted 2026-12-24): the time of the next repeat is 16 bits in seconds.

- **[ADR-384: The repeat time of the SAT values on MQTT is kept in 16 bits (amends ADR-111)](ADR-384-the-repeat-time-of-the-sat-values-on-mqtt-is-kept-in-16-bits-amends-adr-111.md)** 🆕 *(Accepted 2026-12-24)*  
  Guideline-level (ADR-080). The four SAT publish records keep the next repeat in 16 bits of uptime seconds; the 7 to 11 minutes and publishing on change stay. Not built yet (TASK-3792).

- **[ADR-117: SAT Simulation Contract — Bus Isolation, Boiler-Absence Availability, Command Trace](ADR-117-sat-simulation-contract.md)** 🆕  
  Defines the SAT simulation-mode contract: OT-bus isolation, boiler-absence availability handling, and a command trace for bench/emulator validation.

- **[ADR-178: Widen the SAT area-sensor reference to accept a Bluetooth sensor address alongside a Dallas address](ADR-178-widen-the-sat-area-sensor-reference-to-accept-a-ble-mac-alongside-a-dallas-address.md)** 🆕 *(Accepted)*  
  `settings.sat.sSensorArea` becomes `char[4][18]`, so a SAT area-sensor reference can be a 16-character Dallas address or a BLE MAC.

- **[ADR-179: Name the owner of the OpenTherm control setpoint while SAT is enabled](ADR-179-name-the-owner-of-the-opentherm-control-setpoint-while-sat-is-enabled.md)** 🆕 *(Accepted)*  
  While SAT is enabled it owns MsgID 1 (TSet). One predicate, `satOwnsControlSetpoint()`, is consulted by every TSet writer; SAT's own `CS=` goes through `satEnqueueOwnCS()`, and an external `CS=` is refused and reported. The thermostat-timeout setback stays a fail-safe exception.
  **Amended by ADR-380** (Accepted 2026-12-23): the refusal covers eight more heating commands, SH= included; hot water stays free.

- **[ADR-380: While SAT is enabled it refuses every outside heating command, hot water stays free (amends ADR-179)](ADR-380-while-sat-is-enabled-it-refuses-every-outside-heating-command-hot-water-stays-free-amends-adr-179.md)** 🆕 *(Accepted 2026-12-23)*  
  Guideline-level (ADR-080). SH=, SM=, CE=, CL=, CC=, MH=, M2= and BS= join the seven commands that SAT already refuses, on every channel and both boards; HW=, SW=, BW=, MW=, OT=, VS= and SC= stay free.
  **Amended by ADR-413** (Accepted 2026-12-26): with SAT on the MQTT topic `otgw32/room_setpoint` is refused too, and SAT clears an old `BS=` or topic value when it is switched on, so for `BS=` "Values from before stay" no longer holds.

- **[ADR-413: While SAT is on it also refuses the MQTT room setpoint of the OTGW32 and clears an old one when it is switched on (amends ADR-380)](ADR-413-while-sat-is-on-it-also-refuses-the-mqtt-room-setpoint-of-the-otgw32-and-clears-an-old-one-when-it-is-switched-on-amends-adr-380.md)** 🆕 *(Accepted 2026-12-26)*  
  Guideline-level (ADR-080). Robert, entry 710 and a second answer of the same morning. The topic writes the same MsgID 16 as `BS=`. SAT sends `BS=0` once at each switch-on and once after a restart; summer mode, cooling and the operating mode from before stay (TASK-3781).

- **[ADR-195: SAT cold state and CH-enable rule (proposed successor to ADR-150)](ADR-195-sat-cold-state-and-ch-enable-rule-supersedes-adr-150.md)** 🆕 *(Superseded)*  
  Superseded by ADR-199, which keeps its correct parts and fixes two wrong statements. Superseded ADR-150. The per-system cold setpoint (28.2 radiators, 21.0 underfloor) replaces thermo-nova's COLD_SETPOINT 22 at every site. Requested setpoint `<=` cold: CS=10, CH=0, MM at the configured maximum relative modulation, PWM off (unless Force PWM) and its state, guards and held CS reset (TASK-1327, shipped in c3aa767a0). CH from `satChEnableDecide`: CH=0 when cold or in the PWM OFF phase, CH=1 otherwise, including PWM ON (a deliberate departure from thermo-nova). Guideline-level, no CI gate. Waits on Sergeant D's confirmation (TASK-1316 AC3).

- **[ADR-199: SAT cold state and CH-enable rule (supersedes ADR-195)](ADR-199-sat-cold-state-and-ch-enable-rule-supersedes-adr-195.md)** 🆕 *(Accepted)*  
  Supersedes ADR-195. While SAT is the active controller one per-heating-system cold setpoint (28.2 C radiators, 21.0 C underfloor) replaces thermo-nova's `COLD_SETPOINT` 22 at every ported site, with the cutoff at `<=`, and the CH bit is set only in the listed places, each with its reason. Guideline-level, no CI gate. Decision 4 (CH cadence) is replaced by ADR-203.
- **[ADR-433: A PWM pause of SAT sends CH=0 with the calculated setpoint on a PIC gateway where the setpoint did not reach the boiler (amends ADR-199 and ADR-332)](ADR-433-a-pwm-pause-of-sat-sends-ch-0-with-the-calculated-setpoint-on-a-pic-gateway-where-the-setpoint-did-not-reach-the-boiler-amends-adr-199-and-adr-332.md)** 🆕 *(Accepted 2026-12-30)*  
  Guideline-level (ADR-080). For TASK-3945 (entry 708). Only after the watch of TASK-3601 fired; the marker stays through a hand-back after which SAT resumes by itself. The fault stop and the cold cutoff keep CS=10.

  **Amended by ADR-311** (Accepted 2026-12-04): the underfloor cold setpoint is 22.0 C (Sergeant D entry 560), not 21.0.
  **Amended by ADR-332** (Accepted 2026-12-16): a user setting SATminstartsetpoint (default 22) floors the CS on the pre-flame branches only; on every pre-flame path, with or without a start hold, it is max(cold setpoint, user value) (entries 640 and 672; Q-MINSP3 = A, a one-letter reply read as option A); the continuous no-return window waits for Robert (OQ5, TASK-3453) (entries 561, 595, 596, 619, 640, 649, 672; TASK-3269).
- **[ADR-203: SAT sends CS MM and CH on every control update (supersedes ADR-199 decision 4)](ADR-203-sat-sends-cs-mm-and-ch-on-every-control-update-supersedes-adr-199-decision-4.md)** 🆕 *(Accepted)*  
  While SAT is the active controller, a 5 s resend timer sends the latest CS=, MM= and CH= again, also when unchanged (Sergeant D entry 44, "Follow thermo-nova"); TC= stays on change only and the 3 s PWM ON refresh stays. Replaces ADR-199 decision 4 only. Guideline-level, no CI gate.

- **[ADR-204: SAT PID reset triggers (supersedes ADR-197 decision 8)](ADR-204-sat-pid-reset-triggers-supersedes-adr-197-decision-8.md)** 🆕 *(Accepted)*  
  Zeroes the integral and raw derivative of the main PID and the zone integrals on a changed target, preset change or clear, window switch and restore, SAT off to on, the reset_integral command and a changed zone setpoint (Sergeant D entry 73). The request is a flag applied on the loop task, so a REST reset cannot be lost to a concurrent PID update. Replaces ADR-197 decision 8 only. Guideline-level, no CI gate.

- **[ADR-259: SAT halves the PID integral once when the error leaves the deadband and holds it, for the main and the zone PIDs (amends ADR-197)](ADR-259-sat-halves-the-pid-integral-once-when-the-error-leaves-the-deadband-and-holds-it-for-the-main-and-the-zone-pids-partly-supersedes-adr-197.md)** 🆕 *(Accepted)*  
  Amends ADR-197. Guideline-level (ADR-080) with test gates (`tests/test_sat_pid_semantics.py`, `tests/test_sat_pid_cadence.py`). Outside the 0.1 C deadband the integral is halved once on leaving it and then held, instead of reset to 0 as thermo-nova (pid.py:187-189); back inside it accumulates from the held value. Main and zone PIDs. Sergeant D entry 329, Robert's Q-329a B (entry 333); zones by directive, Q-329b open. ADR-204 reset triggers unchanged (TASK-1890).
- **[ADR-408: SAT gains, rounding and the restore of the PID state as decided since ADR-197 (amends ADR-197 and ADR-198)](ADR-408-sat-gains-rounding-and-the-restore-of-the-pid-state-as-decided-since-adr-197-amends-adr-197-and-adr-198.md)** 🆕 *(Accepted 2026-12-25)*  
  Kp uses a fixed factor 2 instead of the heating curve coefficient, for the main PID and the zones; the Kd factor is 0.04; gains round to 6 decimals and the output to 1; the restore after a restart waits for the clock. It records earlier decisions and decides nothing new.

- **[ADR-205: SAT heating curve self-tune: hourly evaluation, daily decision on the curve integral](ADR-205-sat-heating-curve-self-tune-hourly-evaluation-daily-decision-on-the-curve-integral.md)** 🆕 *(Accepted)*  
  An on/off self-tune, on by default, that logs every clean hour and changes the heating curve coefficient at most once a day by 0.1 when the mean curve integral (setpoint minus curve) of the last 3 counted days is outside +-1.0 C; PWM, minimum-output, hot-water, sunny and no-sun-elevation hours do not count, and a step leaves the PID alone (ADR-204). Revisits Sergeant D entry 72; design from entries 160-178, tested in the TASK-1519 simulations. Guideline-level, no CI gate.
  **Amended by ADR-308** (Accepted 2026-12-04): the `min_mod` part of the clean-hour rule does not apply to a tick more than 0.1 C below target (entries 502, 513).

- **[ADR-206: REST API sets the telnet debug log flags by name from one shared table](ADR-206-rest-api-sets-the-telnet-debug-log-flags-by-name-from-one-shared-table.md)** 🆕 *(Accepted)*  
  `GET`/`POST /api/v2/debug/flags` reads and sets the twelve telnet debug flags by name, idempotent, from the one table (`debugFlags.h`) the telnet keys also use; the two simulation switches run their side effect only on a real change; admin route (ADR-056), transient state (TASK-1561).

- **[ADR-207: SAT sends MM, the Immergas TP and CH on change, CS keeps the 5 s resend (partly supersedes ADR-203)](ADR-207-sat-sends-mm-the-immergas-tp-and-ch-on-change-cs-keeps-the-5-s-resend-partly-supersedes-adr-203.md)** 🆕 *(Accepted)*  
  Proposed, guideline-level (ADR-080) with a test gate (`tests/test_sat_cmd_cache.py`). Partly supersedes ADR-203: MM=, the Immergas TP=11:12 and CH= go to the PIC only on a changed value (Sergeant D entry 237), with a 60 s repair resend (Sergeant D entry 239, Q-1570a answered); CS= keeps the 5 s resend. A PIC restart banner clears the cache.

- **[ADR-208: OT-Direct gateway mode applies the CH= override to the relayed thermostat MsgID 0](ADR-208-ot-direct-gateway-mode-applies-the-ch-override-to-the-relayed-thermostat-msgid-0.md)** 🆕 *(Accepted)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_otd_status_relay.py`). In OT-Direct gateway mode a CH= override, while any CS override is active, rewrites bit 0 of the relayed thermostat MsgID 0 frame; the thermostat gets its own bit back in the reply (TASK-1600).

- **[ADR-209: Replay file lines may carry the otframes.log device time and the replay waits the recorded gap](ADR-209-replay-file-lines-may-carry-the-otframes-log-device-time-and-the-replay-waits-the-recorded-gap.md)** 🆕 *(Proposed)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_replay_timing.py`). An `otgw_simulation.log` line in the otframes.log layout is dispatched once its recorded device-time gap has elapsed (clamped 0..60 s); bare frames keep the 750 ms interval (TASK-1508).

- **[ADR-210: REST API streams the stored ESP32 core dump as an admin download](ADR-210-rest-api-streams-the-stored-esp32-core-dump-as-an-admin-download.md)** 🆕 *(Proposed)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_device_coredump_api.py`). `GET /api/v2/device/coredump` behind `checkHttpAuth()` (ADR-056) streams the coredump image from flash in filler chunks as an attachment, 404 when no valid dump, flash access only through `platformCoreDump*()` shims (TASK-1560).

- **[ADR-211: Skip the WiFi config portal on the boot after a WiFi supervisor restart](ADR-211-skip-the-wifi-config-portal-on-the-boot-after-a-wifi-supervisor-restart.md)** 🆕 *(Accepted)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_wifi_skip_portal.py`). The 2.x counterpart of 1.x ADR-099 (WiFi portal skip). A WiFi supervisor restart (dead link or `WIFI_FAILED`) writes a one-boot mark in RTC_NOINIT memory; that boot opens neither the config portal nor the prerelease AP fallback while the saved network is away, finishes `setup()` offline and lets `loopWifi()` retry. Power cycle, no credentials and triple reset still get the portal (TASK-1455).

- **[ADR-258: A WiFi probe that cannot run for lack of memory counts as dead when the largest free block is under 4 KB](ADR-258-a-wifi-probe-that-cannot-run-for-lack-of-memory-counts-as-dead-when-the-largest-free-block-is-under-4-kb.md)** 🆕 *(Accepted)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_wifi_deadlink.py`). User Decision (Robert, option A). The dead-link supervisor no longer skips a probe that cannot run for lack of memory ('heap not healthy', 'no pcb', 'no echo buffer') when the check is armed and the largest free block is under 4 KB: it counts as dead and the existing path (8 dead, reconnect, 8 more, restart, cap 3, ADR-211 portal skip) recovers a unit whose loop still runs but whose network is starved. ADR-107 unchanged (TASK-2026).
  **Amended by ADR-330** (Accepted 2026-12-12): under a starved heap a REST request without a completed response counts as a dead tick even when the gateway answers ping; a quiet unit keeps the ICMP rule.
  **Amended by ADR-382** (Accepted 2026-12-23): on the wire the ping also runs at low heap.

- **[ADR-212: Load the Web UI assets natively behind a bounded server-side file queue](ADR-212-load-web-ui-assets-natively-behind-a-bounded-server-side-file-queue.md)** 🆕 *(Proposed)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_web_file_scheduling.py`). Native stylesheet, deferred script and font preloads replace the JavaScript loader; when both file slots are busy, up to four file requests wait in arrival order for up to 10 s instead of getting 503. Queued requests do not count as senders under ADR-188. Open caveat: lower heap minimum when two files stream at once (TASK-1659).

- **[ADR-213: Record a local diagnostic event stream in a bounded on-device ring and stream it as a binary download](ADR-213-record-a-local-diagnostic-event-stream-in-a-bounded-on-device-ring-and-stream-it-as-a-binary-download.md)** *(Superseded by ADR-268)*  
  Guideline-level (ADR-080), no gate yet. Opt-in, local-only recording of OT frames, PIC commands and responses, MQTT publishes and external inputs in a compact versioned binary format (4 KB blocks with a sequence number, repeat records), a 1 MB PSRAM ring of self-decoding 4 KB blocks allocated once, no on-device ring on boards without PSRAM, and a streamed `GET /api/v2/diag/recording?since=` download; measured budget in `docs/diagnostics/recording-budget-1470.md` (TASK-1470). Six open questions for the maintainer.

- **[ADR-214: Diagnostic recording identifies topics and settings by a 16-bit FNV-1a hash of the lowercased name (amends ADR-213 decision on the fixed id table)](ADR-214-diagnostic-recording-identifies-topics-and-settings-by-a-16-bit-fnv-1a-hash-of-the-lowercased-name-amends-adr-213-decision-on-the-fixed-id-table.md)** *(Superseded by ADR-268)*  
  Guideline-level (ADR-080); the host collision check over the real name lists (TASK-1666/1667) is its gate. Amends ADR-213: ids are a 16-bit FNV-1a hash instead of a device table, names travel in the file header, OT repeats have one type per source, text is len u8 with 255 = cut, the repeat caches sit outside the 4 KB ring (no-PSRAM start needs 9984 B free), REST route ids are listed with names in the header.

- **[ADR-268: Retire diagRec: the remote telemetry recorder's local ring becomes the one local diagnostic recorder](ADR-268-retire-diagrec-the-remote-telemetry-recorder-s-local-ring-becomes-the-one-local-diagnostic-recorder.md)** 🆕 *(Accepted, supersedes ADR-213 and ADR-214)*  
  Decision maker Robert (2026-11-20): diagRec is removed in full in 2.0.0, in the same change that brings the remote telemetry recorder's local ring (PSRAM 1.5 MB, 8 KB heap without PSRAM) into the normal build. `/api/v2/diag/recording*` keeps its paths and status keys, served from the new ring ("OTGWMIX1" download); the capture tool reads the new format or skips it. On acceptance it supersedes ADR-213 and ADR-214. Guideline-level (ADR-080); verified by the RecRing host test, a capture-tool fixture test and an `nm` check that no DiagRecorder symbol is left.
  **Amended by ADR-315** (Accepted 2026-12-11): the same ring is also the upload's one outage buffer; the route serves only the last local recording's window.
  **Correction (TASK-3026 bench, 2026-11-22):** without PSRAM the 8 KB heap ring is in practice not available. A local start needs one free block for the recorder buffers, its 10 KB task stack and the 8 KB ring, plus the 5120 B ADR-030 margin; otherwise it is refused before anything is allocated. On the no-PSRAM bench unit every start was refused ('free heap would drop below 5120 B', maxblock 28660). Decision 4 and the bench line of this ADR overstate it; ADR-315 decision 10 carries the correction.

- **[ADR-215: Serve each web page as one gzipped file with an ETag (partly supersedes ADR-139, ADR-190 and ADR-192)](ADR-215-serve-each-web-page-as-one-gzipped-file-with-an-etag.md)** 🆕 *(Proposed)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_webui_pages.py`, `tests/test_build_staging.py`). The build inlines each page's CSS, JavaScript and fonts (`scripts/webui_pages.py`) and gzips it: `v2.html.gz` and `FSexplorer.html.gz` on LittleFS, the update pages as gzipped PROGMEM arrays in the generated `updateServerHtml.h`. Every page is served with `Content-Encoding: gzip`, `no-cache` and an ETag, 304 on a match; FSexplorer stays self-contained; `scripts/ota_flash.py --webui` pushes the pages to a live board. Measured in PR #697: 1.1–1.4 s first load, no file 503s with two tabs (TASK-1640, GitHub #692).

- **[ADR-216: Cap each web connection's lwIP send queue at two segments](ADR-216-cap-each-web-connection-s-lwip-send-queue-at-two-segments.md)** 🆕 *(Accepted)*  
  `webBeginRequest()` lowers each port-80 connection's lwIP send buffer (`snd_buf`) to `WEB_TCP_SEND_CAP` = 2,872 bytes (2 x MSS) through `platformTcpCapSendBuffer()`, only while the connection has nothing unsent; 2,872 is also the floor, below it ESPAsyncWebServer's response copy would stall.

- **[ADR-217: While SAT is enabled, the Classic port 25238 bridge filters inbound lines and drops CV control commands and binary data](ADR-217-while-sat-is-enabled-the-classic-port-25238-bridge-filters-inbound-lines-and-drops-cv-control-commands-and-binary-data.md)** 🆕 *(Accepted)*  
  Binding (ADR-080), gated by `tests/test_bridge25238_sat_filter.py` on the real `handlePICSerial()`. With SAT off port 25238 stays byte-transparent; with SAT on each inbound line is held to CR, CS/CH/MM/C2/H2/TT/TC and non-text lines are dropped and counted (`ext_bridge_dropped`), allowed lines pass byte-identical (TASK-1695).

- **[ADR-218: Allow outbound TLS client requests on boards with PSRAM, inbound stays plain HTTP (amends ADR-003)](ADR-218-allow-outbound-tls-client-requests-on-boards-with-psram-inbound-stays-plain-http-amends-adr-003.md)** 🆕 *(Accepted)*  
  Robert's TLS rules (PSRAM boards only, mini CA bundle, fallback or disable per feature) with the 2026-11-07 proof of concept. Accepted 2026-11-26 by Robert (DM 1575375907462316074, unconditional); first user: remote telemetry (TASK-1689).
- **[ADR-263: BLE and remote telemetry buffers may be allocated once from PSRAM at init (partly supersedes ADR-053)](ADR-263-ble-and-remote-telemetry-buffers-may-be-allocated-once-from-psram-at-init-partly-supersedes-adr-053.md)** 🆕 *(Accepted)*  
  BLE and remote telemetry buffers come from PSRAM once at init and are never freed; other features keep ADR-053. Amended for mbedTLS by ADR-313 (Proposed).
- **[ADR-312: Accept the blacklist-scrub residual risk for the first remote telemetry beta, with an honest consent text and a whitelist as follow-up (amends ADR-302 decision 3)](ADR-312-accept-the-blacklist-scrub-residual-risk-for-the-first-remote-telemetry-beta-with-an-honest-consent-text-and-a-whitelist-as-follow-up-amends-adr-302-decision-3.md)**
  For the first remote telemetry beta the blacklist scrub's residual risk is accepted on three conditions (honest consent text, beta-only validity, a whitelist before the first stable 2.x); second residual: bridge-origin command text. Proposed, Robert decides.
  **Amended by ADR-367** (Accepted 2026-12-23): points 1 to 4 of the second residual and one sentence of point 5; the run on an OT-Direct unit is no longer a condition for the first stable 2.x.
  **Amended by ADR-385** (Accepted 2026-12-24): condition 3, the whitelist, no longer has to be there before the first stable 2.x.
- **[ADR-385: The first stable 2.x may ship without the telemetry whitelist, and the whitelist has no fixed release (amends ADR-312)](ADR-385-the-first-stable-2-x-may-ship-without-the-telemetry-whitelist-and-the-whitelist-has-no-fixed-release-amends-adr-312.md)** 🆕 *(Accepted 2026-12-24)*  
  Guideline-level (ADR-080). Stable 2.x may ship with the present filter; the whitelist stays wanted work without a fixed release, and the consent text does not change.
- **[ADR-313: The mbedTLS allocator serves every mbedTLS user from PSRAM first on boards with PSRAM (amends ADR-263)](ADR-313-the-mbedtls-allocator-serves-every-mbedtls-user-from-psram-first-on-boards-with-psram-amends-adr-263.md)** 🆕 *(Proposed)*  
  One run-time hook puts every mbedTLS block (telemetry upload, WiFi supplicant) in PSRAM first, with an internal fallback and the TASK-3001 floor; an exception to ADR-263's "other features" and "no churn" rules. Acceptance waits for a bench run (WiFi joins, OTA, flash writes during a handshake, heap, a board without PSRAM). Flip review S7.
- **[ADR-315: One PSRAM ring is the only remote telemetry outage buffer: the uploader and the local download read it (amends ADR-268 and ADR-302)](ADR-315-one-psram-ring-is-the-only-remote-telemetry-outage-buffer-the-uploader-and-the-local-download-read-it-amends-adr-268-and-adr-302.md)** 🆕 *(Accepted 2026-12-11)*  
  Robert's single buffer (DM 1578017820548145245): the PSRAM send queue goes, the uploader reads the RecRing through its own cursor and sends a copy, a hand-off staging area of at most 4 records keeps the 10 ms capture rule, the LAN route serves the ring only when local recording ran this boot, and ADR-302's "no ring" means the upload buffer. Gate: tests/test_rec_ring_upload_cursor.py (TASK-3217).
  **Amended by ADR-417** (Accepted 2026-12-26): decision 2: a small task of its own moves the records from staging into the ring, also while an upload runs, and a slot is freed only when its record is stored or discarded on purpose.
  **Amended by ADR-418** (Accepted 2026-12-26): decision 4: a 200 releases a record only with the id of the stored record, and the waits between the three refusals before a drop are about 5 and 10 minutes.

- **[ADR-418: A telemetry record is ticked off only on proof of storage, and is dropped only after three refusals with 5 and 10 minutes in between (amends ADR-315 and ADR-353)](ADR-418-a-telemetry-record-is-ticked-off-only-on-proof-of-storage-and-is-dropped-only-after-three-refusals-with-5-and-10-minutes-in-between-amends-adr-315-and-adr-353.md)** 🆕 *(Accepted 2026-12-26)*  
  Guideline-level (ADR-080). A 400 from a login is no refusal; a dropped record is counted as lost; no second place holds records.

- **[ADR-417: A task of its own moves telemetry records from staging into the ring, and a slot is freed only when its record is stored (amends ADR-315)](ADR-417-a-task-of-its-own-moves-telemetry-records-from-staging-into-the-ring-and-a-slot-is-freed-only-when-its-record-is-stored-amends-adr-315.md)** 🆕 *(Accepted 2026-12-26)*  
  Guideline-level (ADR-080). Stack in PSRAM, without a fallback to internal memory; records keep their order; boards without PSRAM do not change.
- **[ADR-316: Grow the 4MB app slot to 2368K and shrink LittleFS to 640K, layout safeboot3, one USB migration before the 2.0.0 stable (amends ADR-298 and ADR-191)](ADR-316-grow-the-4mb-app-slot-to-2368k-and-shrink-littlefs-to-640k-layout-safeboot3-one-usb-migration-before-the-2-0-0-stable-amends-adr-298-and-adr-191.md)** *(Accepted 2026-12-06)*  
  Robert's B (DM 1578018197066481676) and rebuild-before-the-beta (DM 1578018406031032405): one more 64K step from LittleFS to app0. The bridge guards published since beta.496 refuse safeboot3 over WiFi, so there is no new bridge; public units migrate once over USB. Every ADR-298 guard and mirror carries over (TASK-3218).
- **[ADR-390: Every build compares the size of the image with a recorded size, and growth needs a reason](ADR-390-every-build-compares-the-size-of-the-image-with-the-last-one-and-growth-needs-a-reason.md)** 🆕 *(Accepted)*  
  Growth over 1 KB needs the coordinator, over 4 KB an equal saving or Robert; the baseline goes down after every clean-up.
- **[ADR-317: A paused or blocked remote telemetry gateway backs off to at most 15 minutes, and the maintainer can stop and resume one gateway (amends ADR-299)](ADR-317-a-paused-or-blocked-remote-telemetry-gateway-backs-off-to-at-most-15-minutes-and-the-maintainer-can-stop-and-resume-one-gateway-amends-adr-299.md)** 🆕 *(Proposed)*  
  Part A: a paused or blocked gateway probes with the normal backoff capped at 15 minutes, so a lifted block is noticed within 15 minutes. Part B (Robert, 2026-12-03): the maintainer can stop and resume one gateway from the collection point; the user's opt-in, the consent text and consent_ver do not change (TASK-3213 P4/P5). Amended by ADR-326: second residual point 5 holds until the whitelist, which also covers `EV_RESPONSE`; the response direction is decided.  
  **Amended by ADR-419** (Accepted 2026-12-26): Part A: a paused or blocked gateway waits at most 10 minutes, not 15. Part B: a stopped gateway checks every 10 minutes.

- **[ADR-326: The answer to a port 25238 bridge command stays in the remote telemetry recording as a named residual until the debug-text whitelist (amends ADR-302 decision 8 and ADR-312)](ADR-326-the-answer-to-a-port-25238-bridge-command-stays-in-the-remote-telemetry-recording-as-a-named-residual-until-the-debug-text-whitelist-amends-adr-302-decision-8-and-adr-312.md)** 🆕 *(Accepted 2026-12-05, amends ADR-302 decision 8 and ADR-312)*  
  Option chosen by Robert on 2026-12-05 (DM 1578644143171833867, answer a to DM 1578643849155448973); accepted by Robert, answer A, DM 1578648391938871357. The boiler's answer to a bridge command (`EV_RESPONSE` and its debug line) stays recorded on both boards, scrubbed, without origin tracking, until the debug-text whitelist of ADR-312; the whitelist covers the debug line and `EV_RESPONSE`. No code change.
- **[ADR-328: Derived dashboard collections and copies of the PocketBase data fall under the 30-day retention and the 7-day deletion, enforced in PocketBase (amends ADR-302)](ADR-328-derived-dashboard-collections-and-copies-of-the-pocketbase-data-fall-under-the-30-day-retention-and-the-7-day-deletion-enforced-in-pocketbase-amends-adr-302.md)** 🆕 *(Accepted 2026-12-06, Robert, interactive: "Accepteren (Recommended)")*  
  Derived dashboard collections (`dash_hot`, `dash_series`, `dash_decode_cache`, `dash_unit_stats`, `dash_aggregates`) are records under ADR-302: deleted with the batches in one transaction and purged by a PocketBase cron hook, not only by the dashboard job. Full copies of `pb_data` with telemetry are deleted within 7 days (Robert, interactive 2026-12-06: "7 dagen (Recommended)"). De-registration leaves tombstone and audit rows as now, addresses included (Robert: "C: laten zoals nu"); the conflict with the no-IP rule stays as a known residual risk. Tasks: TASK-3291, TASK-3292, TASK-3293, TASK-3294.
- **[ADR-329: The SAT reference is the latest Alexwijn SAT 5.x release; the pinned thermo-nova 7beaaf5 copy and thermo-nova-spec.md are historical only (amends ADR-292)](ADR-329-the-sat-reference-is-the-latest-alexwijn-sat-5-x-release-the-pinned-thermo-nova-7beaaf5-copy-and-thermo-nova-spec-md-are-historical-only-amends-adr-292.md)**  *(Accepted 2026-12-07)*  
  Rank 4 of the SAT ground truth is the latest released Alexwijn SAT 5.x, read from `other-projects/SAT-develop/` at the commit in its `UPSTREAM_COMMIT` (5.1.0 = `9c2fad9`). The pinned thermo-nova copy at 7beaaf5 is not provided any more and `docs/sat/thermo-nova-spec.md` is historical; old 7beaaf5 citations stay valid through `OTGW-reference/SAT-git`. Robert, interactive 2026-12-06 23:43: "Dit is een oude referentie verplaatst de referentie naar de nieuwe versie van het SAT component van Alex wijn". TASK-3040.
- **[ADR-330: Under a starved heap the WiFi supervisor counts app-level progress: a REST request with no completed response in 120 s counts as dead even when the gateway answers ping; a quiet unit is never affected (amends ADR-258 and ADR-261)](ADR-330-under-a-starved-heap-the-wifi-supervisor-counts-app-level-progress-a-rest-request-with-no-completed-response-in-120-s-counts-as-dead-even-when-the-gateway-answers-ping-a-quiet-unit-is-never-affected-amends-adr-258-and-adr-261.md)** 🆕 *(Accepted 2026-12-12)*  
  While the largest free block is under 4096 B, a REST request with no completed response within 120 s makes a probe tick dead even when ICMP answers, and for that unit "MQTT connected" or a request that only arrived no longer counts as a witness. A quiet unit (no REST request in the window, an MQTT-only unit included) keeps the ICMP rule and the witness of ADR-258/261, so it never restarts by this rule. Robert, interactive 2026-12-06 23:41: "A: ja, met guard tegen rustige units"; 2026-12-12 items 7 A (only units with REST traffic) and 8 A (the MQTT keepalive getter deferred to TASK-3431). TASK-2038.
  **Amended by ADR-399** (Accepted 2026-12-24): on the cable a count of its own and straight to the restart.
  **Amended by ADR-403** (Accepted 2026-12-25): a web request counts only when MQTT cannot send either, and a refused request counts too.
- **[ADR-331: The 7-day curve advice is reset by its own command, sat/advice_reset on MQTT and POST /api/v2/sat/advice_reset, which clears the RAM ring and /sat_advice7d.json together on the loop task (amends ADR-310)](ADR-331-the-7-day-curve-advice-is-reset-by-its-own-command-sat-advice-reset-on-mqtt-and-post-api-v2-sat-advice-reset-which-clears-the-ram-ring-and-sat-advice7d-json-together-on-the-loop-task-amends-adr-310.md)** (Superseded by ADR-352, 2026-12-18; was Accepted 2026-12-10)  
  One command on both SAT surfaces clears the advice ring and its file in the same loop pass (REST queues, loop runs, as reset_water_total); a restore from a missing or empty file leaves an empty ring; reset_integral and flush never touch the advice. TASK-3173 AC12, milestone 2.1.0.
  **Amended by ADR-340** (Proposed 2026-12-11): amends decision 3 (the literal `LittleFS.remove`): a reset keeps the 3 h coefficient settle and rewrites `/sat_advice7d.json` without days, keeping the last-seen coefficient; the bench check becomes "holds no days (`"d":[]`)".

- **[ADR-332: SAT minimum start setpoint: a user setting, default 22, floors the CS only until the flame lights; the PWM off phase, cold cutoff and hot water keep their values (amends ADR-199)](ADR-332-sat-minimum-start-setpoint-a-user-setting-default-22-floors-the-cs-only-until-the-flame-lights-pwm-off-cold-cutoff-and-hot-water-keep-their-values-amends-adr-199.md)** *(Accepted 2026-12-16)*  
  Entries 561, 595, 596 (2.0.0 by entry 600): one value for all systems, 10 to 80, step 0.1; dropped at satIsFlameOn(); PWM OFF 10, cold cutoff 10, hot water, SAT off, frost guard, fault stop 10, summer simmer 10 and valves closed 10 never lifted; no floor in the entry-263 no-return window; the continuous start hold is floored too (entry 619, Q-MINSP2b = A). Pre-flame floor = max(cold setpoint, user value): Sergeant D's Q-MINSP2a = A (entry 640, 2026-12-11). Robert: keep in 2.0.0; TASK-3269 starts after the Q-MINSP2a answer; accept after its host tests (DM 1580815474344722605, entry 634).
  **Amendment note 2026-12-22 (TASK-3453, register entry 696)**: Robert, interactive, 23:00: "Nee, alleen PWM (Recommended)". Register entry 263 covers the PWM start only. The open question 5 that the Context of ADR-332 splits out (the continuous no-return start-up window sends the request while entry 263 says the previous CS is kept) is closed by it: the code is right and the code comment is wrong. In continuous mode that window sends the request with the pre-flame floor of ADR-359. No behaviour changes; the comment in `satContinuousSetpoint()` is corrected in the next firmware commit after beta.750. The ADR text itself is not edited (Accepted).

- **[ADR-333: SAT hands control back to the thermostat when the flow temperature (ID25) is Data-Invalid or older than 60 s, and resumes in the mode it had before (replaces the keep-control flow-missing rule of entries 218 and 241)](ADR-333-sat-hands-control-back-to-the-thermostat-when-the-flow-temperature-id25-is-data-invalid-or-older-than-60-s-and-resumes-in-the-mode-it-had-before-replaces-the-keep-control-flow-missing-rule-of-entries-218-and-241.md)** (Accepted, 2026-12-11; Robert "A", DM 1580815844823531613)  
  Entries 471 point 2 and 472 (Q-471a = A): the 60 s limit stays, the consequence becomes a hand-back through the outside-temperature pause mechanism (flag flow_temp_missing, MQTT sat/flow_temp_missing). Sergeant D 2026-12-10: 360 s boot grace (entry 620), PM=25 kept during the hand-back (621), no flow hand-back while the boiler fault bit is set (623; the fault stop of TASK-3328 is built, release 2.0.0 by entry 625), resume in the mode SAT had (624, PWM through ADR-338, whose code lands no earlier than its acceptance). TASK-3036.
  **Consequence not in the ADR text** (noted here because ADR-333 is Accepted; architect, 2026-12-11): once TASK-3036 lands, a thermostat in gateway mode that never reads ID25 and never asks an ID the boiler does not support gives SAT no flow on either board, so SAT hands back after the 360 s grace and stays handed back (permanent, not flapping) unless an alternative slot appears (SAT's PM=25 on the PIC, the gateway's own schedule on OT-Direct). Before ADR-333, entries 218 and 241 kept SAT in control without a flow. Architect's parse of the equipment matrix, 11 Dec 2026, best effort: 6 of 122 thermostats with data were never seen asking ID25 (the matrix shows whether an ID was asked, not how often; uploads per column not checked).
  **Amended by ADR-344** (Accepted 2026-12-12): a fault that starts during the hand-back ends it and the fault stop runs (entries 656, 658); the open Q-FAULTORDER2 line and the "2.1.0" for TASK-3386 are out of date (milestone 2.0.0).
  **Note (2026-12-22): the fault stop sends more than this ADR names (ADR-347, Accepted 2026-12-12).** Besides `CH=0` and `CS=10` it sends the configured maximum `MM` and pauses PWM (entries 641 and 642).
- **[ADR-334: The frost guard also acts during a SAT hand-back when no thermostat is on the bus (amends ADR-294)](ADR-334-the-frost-guard-also-acts-during-a-sat-hand-back-when-no-thermostat-is-on-the-bus-amends-adr-294.md)** (Accepted, 2026-12-10, amends ADR-294)  
  Robert's "B" on ADR-333 OQ2: the frost guard treats SAT as owner only while SAT is enabled and not handed back (outside-temperature or flow hand-back); thresholds 6 / 7 C unchanged (entry 485). satOwnsControlSetpoint() itself does not change. TASK-3036, TASK-3021.
  **Amended by ADR-344** (Accepted 2026-12-12): while a fault stop runs SAT is not handed back, so the guard stays off, also at 6 C or lower (entry 658); the owner input is unchanged.
  **Amended by ADR-379** (Accepted 2026-12-23): "a thermostat on the bus blocks the guard" becomes "a thermostat that asks for heat blocks the guard".
  **Amended by ADR-381** (Accepted 2026-12-23): SAT in control no longer keeps the guard off.
  **Amended by ADR-423** (Accepted 2026-12-26): a safety stop of SAT counts as a hand-back too, so after it the guard acts as with SAT switched off.

- **[ADR-423: The frost guard also acts after a safety stop of SAT (amends ADR-334)](ADR-423-the-frost-guard-also-acts-after-a-safety-stop-of-sat-amends-adr-334.md)** 🆕 *(Accepted 2026-12-26)*  
  Guideline-level (ADR-080). After a safety stop the guard sends CS=30 and CH=1 itself when the room is at 6 C or colder, by the rules of ADR-379.
- **[ADR-335: An OTGW32 without stored WiFi tries Ethernet before the WiFi setup portal (amends ADR-127)](ADR-335-an-otgw32-without-stored-wifi-tries-ethernet-before-the-wifi-setup-portal-amends-adr-127.md)** 🆕 *(Proposed 2026-12-09)*  
  Robert's "A" (DM 1580352682034602107): a possible OTGW32 with no stored WiFi resolves its mode and probes Ethernet before the portal and skips the portal on link plus address; every other unit stays portal-first; a boot-loop guard in RTC_NOINIT that counts only crash resets (Robert "B", DM 1580900184504672380, 2026-12-11). Ships in 2.1.0 with its W5500 bench TASK-3411 (Robert "B: naar 2.1.0", 2026-12-11); the 2.0.0 stable stays portal-first.
- **[ADR-336: The location becomes a general setting asked in onboarding and required for remote telemetry, with unchanged telemetry wire names (amends ADR-318 and ADR-299)](ADR-336-the-location-becomes-a-general-setting-asked-in-onboarding-and-required-for-remote-telemetry-with-unchanged-telemetry-wire-names-amends-adr-318-and-adr-299.md)** (Accepted, 2026-12-10)
  Robert 2026-12-09 (A1, B1): the location moves to settings.location, is always asked in the general wizard and is required before remote telemetry is switched on; opt-out only while telemetry is off. Every name a decoder or dashboard reads stays: EV_SETTING SATweatherlat/SATweatherlon and the MQTT topics sat/weather_lat|lon.
  **Amended by ADR-345** (Accepted 2026-12-18): Decision 1's "2 decimals" becomes 4 decimals in settings.ini on all four keys, so every recorded copy rounds to the same 0.1-degree cell.
  **Amended by ADR-346** (Accepted 2026-12-18): Decision 5 gains the rule that a place write is ignored while the opt-out is set.
- **[ADR-337: The remote telemetry device record carries the location at 0.1 degree and every location change reaches it (amends ADR-302 and ADR-318)](ADR-337-the-remote-telemetry-device-record-carries-the-location-at-0-1-degree-and-every-location-change-reaches-it-amends-adr-302-and-adr-318.md)** (Accepted, 2026-12-10)
  Robert 2026-12-09 (C1): devices.lat/lon at 0.1 degree, null = not set, sent in its own PATCH after every location change and retried until it succeeds; nulled 30 days after the newest batch so the consent text stays true; consent_ver unchanged.
  **Note (2026-12-12, PocketBase)**: a PocketBase number field has no null, so the null of Decisions 1, 3 and 5 is stored and echoed as 0 (dashboard-builder's reading of the PocketBase docs, to be pinned on the real server under TASK-3343). Decision 6 already reads 0,0 as not set, and the firmware counts an echo of 0 on both axes as the echo of null (`locParse`/`locSame` in `RemoteTelemetryLocSync.h`, TASK-3341). The schema must accept 0 on both fields (not required), or an opt-out never reaches the record. A note on storage, not a change of the decision; the ADR text stays as accepted.
  **Note (2026-12-12, location PATCH without an answer)**: the location PATCH goes out only after a batch that got 200 (`remoteTelemetryLocSyncSend()` and its caller in `RemoteTelemetryDevice.h`, TASK-3341 lane), so the upload backoff never sees a PATCH-only failure. Decision 4 is read with a cap, to be built in TASK-3341 (coordinator go 2026-12-12): after three LATER results in a row (no answer, 5xx, 401) the next one is treated as a refusal, not tried again before the next login or token refresh, and counted in `loc_sync_fail`. That gives at most three tries per 15-minute refresh, about 12 an hour, against up to 60 an hour without the cap; Decision 4 still keeps retrying, now at the refresh cadence. A bound inside Decision 4, not a new class; the ADR text stays as accepted. Known gap: a persistent 401 on the PATCH alone clears the token, and the next login resets the count, so that case stays one login per upload.
  **Amended by ADR-401** (Accepted 2026-12-24): the 30-day clearing of the location stays for the device record; the registration keeps its own location.
- **[ADR-338: SAT continues a paused PWM after an outside-temperature or flow hand-back instead of starting in continuous (amends ADR-305)](ADR-338-sat-continues-a-paused-pwm-after-an-outside-temperature-or-flow-hand-back-instead-of-starting-in-continuous-amends-adr-305.md)** 🆕 *(Accepted 2026-12-11, amends ADR-305)*  
  Guideline-level (ADR-080), host tests on the real code. Sergeant D entries 622 (Q-START1b = A), 624 (Q-HANDBACK1 = A) and 626 (Q-HANDBACK4 = A, both hand-backs): an outside-temperature or flow hand-back from PWM keeps the mode PWM and pauses it with the ADR-323 pause (no `satSetControlMode()`, no `_pwm_entryPending`); the resume follows the off time since the anchor and the per-hour limit; a restart during the hand-back comes back continuous (saved flag off, entry 628). OpenTherm-loss hand-back, switch-off and safety trip unchanged. Release 2.0.0 (entry 627). Decided: a flame the thermostat lit that burns at the resume goes out until the off time has passed (Decision point 5, option A, Q-HANDBACK5, entry 638). Open: OpenTherm loss. Robert: accept after the OQ6 answer (DM 1580814774982156431, entry 633); condition met by entry 638. Code: TASK-3312 (outside temperature) and TASK-3036 (flow), built together, landing no earlier than the acceptance.
  **Related ADR-344** (Accepted 2026-12-12): the `:192` line that calls a fault against the OpenTherm-loss hand-back (Q-FAULTOTLOSS1) and a fault that starts after a hand-back (Q-FAULTORDER2) open is overtaken: entries 647 and 656 answer them, and ADR-344 builds the second; ADR-338 itself is unchanged.
  **Amended by ADR-371** (Accepted 2026-12-22): the OpenTherm-loss hand-back follows the same rule (entry 657). In ADR-338 the OpenTherm loss no longer counts in the last Must Not and the first Exception, and the Verification line that keeps it unchanged no longer holds; the rest stays. The code follows with TASK-3426.
- **[ADR-340: The 5.1.0 curve advice as built: about 630 B of RAM, a v2 file of closed days written on change, a reset that keeps the coefficient settle, and log and MQTT rules (amends ADR-310 and ADR-331)](ADR-340-the-5-1-0-curve-advice-as-built-about-630-b-of-ram-a-v2-file-of-closed-days-written-on-change-a-reset-that-keeps-the-coefficient-settle-and-log-and-mqtt-rules-amends-adr-310-and-adr-331.md)** 🆕 *(Proposed 2026-12-11, amends ADR-310 and ADR-331)*  
  Guideline-level (ADR-080), host tests on the real code of TASK-3173. Records the advisor as built: store about 630 B; `/sat_advice7d.json` v2 holds only closed days, the last-seen coefficient and the settle start, written on change (a reboot loses the running day, approximation A8; a v1 file is not read); a per-call stack buffer replaces the shared ADR-090-guarded one; SATADVS sample, SATADVD day, SATADVE evaluation, SATADVX hourly; a reset keeps the 3 h coefficient settle and rewrites the file without days (bench: file holds no days); absent MQTT values stay at their last value. Coordinator decisions F1, F3, F5, F7 (2026-12-11); entries 564 to 570.

- **[ADR-341: The GitHub update source offers a web-files-only repair of the running release when the web files do not match the firmware (amends ADR-321 item 4)](ADR-341-the-github-update-source-offers-a-web-files-only-repair-of-the-running-release-when-the-web-files-do-not-match-the-firmware-amends-adr-321-item-4.md)** 🆕 *(Accepted 2026-12-11, amends ADR-321)*  
  Guideline-level (ADR-080), host and browser tests of TASK-3383. When hash-check reports `match === false` and the unit runs the very build (version and githash) that GitHub Pages lists as the newest release of its channel, `/update` offers "Repair web files (<version>)": only the web-files step, after the item 5 confirm dialog and the item 8 settings download (which runs before the web-files write, as a repair has no handover); done only on `match === true` with `fs_hash` equal to the manifest githash. Every other rule of ADR-321 item 4 stays.
- **[ADR-342: delete-day and delete-all leave dash_aggregates to its 2-day expiry instead of emptying it in the delete transaction (amends ADR-328 point 1)](ADR-342-delete-day-and-delete-all-leave-dash-aggregates-to-its-2-day-expiry-instead-of-emptying-it-in-the-delete-transaction-amends-adr-328-point-1.md)** 🆕 *(Rejected 2026-12-18: Robert's decision D20b of 2026-12-14 reversed it, dashboard commit 3b7ef4c is live; ADR-328 point 1 holds)*  
  Robert's "A: zoals gebouwd" (D20b, 2026-12-11): the delete hooks of dashboard commit `3959216` keep the fleet blob `dash_aggregates`, because emptying it blanked every unit page until the next job run; its rows expire 2 days after `generated_at` (dashboard job and the PocketBase cron of ADR-328 point 4), so deleted figures are gone in about 2 days and 1 hour, inside ADR-302's 7 days. Guideline-level, gated by the dashboard tests.
- **[ADR-343: SAT tolerance band: a heat pump's CH burn runs 600 s before a band stop (amends ADR-250 and ADR-253)](ADR-343-sat-tolerance-band-a-heat-pump-s-ch-burn-runs-600-s-before-a-band-stop-amends-adr-250-and-adr-253.md)** 🆕 *(Proposed 2026-12-11, amends ADR-250 and ADR-253)*  
  Guideline-level (ADR-080), host test in the code task TASK-3422. Sergeant D entry 650 (Q-HPBAND1 = A): for a heat pump (`SAT_SRC_HEAT_PUMP`) a band stop waits for 600 s of burn instead of 180 s, in PWM and in continuous mode, the same figure as the PWM ON phase hold (`satGetMinOnTimeSec()`); gas boiler, hybrid (entries 188, 197) and `AUTO` keep 180 s. Anchors, the 600 s minimum CH-off of ADR-253 and the other stop paths are unchanged. Release 2.0.0 (Robert, entry 654). The wait acts on the stop edge only and never ends a running band pause (Robert, entry 659, TASK-3422 AC6): ADR-250 and ADR-253 already say so; the code follows since 569cf1a7c. The stop-edge rule is Robert's (entry 659), not yet confirmed by Sergeant D. The heat pump cold cutoff (entries 667, 669) is a separate decision. Second reader: Opus, 2026-12-17.
- **[ADR-350: SAT cold cutoff of a heat pump waits for 600 s of burn and of a hybrid for 180 s, a gas boiler keeps acting at once (amends ADR-305 decision 8)](ADR-350-sat-cold-cutoff-of-a-heat-pump-waits-for-600-s-of-burn-every-other-source-keeps-acting-at-once-amends-adr-305-decision-8.md)** (Accepted 2026-12-19; proposed 2026-12-12, revised 2026-12-19: Sergeant D answered Q-HPCOLD2-1 to -3; Q-HPCOLD2-4 decided under the 24 hour rule, SD-AUTO-20261219-01, our advice, open to his correction; Q-HPCOLD3-1 answered B by Sergeant D, entry 687, and Q-HPCOLD3-2 answered A, entry 688; no open point left for him)
  Guideline-level (ADR-080) until the heat pump cases are in `tests/test_sat_cold_cut_min_burn.py`. Amends ADR-305 decision 8 (third bullet) and ADR-199 decision point 2 for the heat pump only; it does not change the band stop of ADR-343. Behaviour: Sergeant D, register entry 667 (Q-HPCOLD1 option B, 2.0.0); Robert, entry 669: ships in 2.0.0 and narrows his entry 519. Proposal of the architect: hold the four cutoff effects (CS, PWM pause, modulation clear, CH bit) until the lit flame has burned `satMinBurnMs()`, counted from the flame-on edge (the PWM anchor can stay 0 while the latch skips the schedule, so the band helper could hold forever).
  **Amendment note 2026-12-22 (TASK-3502, register entry 694)**: Robert, interactive, 20:15: "A houden". The refute review of the implementation found that one paragraph of the Decision ("Arming conditions versus the hold") breaks the ADR's own Must "the hold never raises CH from 0 to 1": a fault stop, closed valves or the summer simmer that sends CH 0 during a running hold returns before the latch, the hold flag stays set, and the next tick that reaches the hold sent CH 1 at a request at or below cold. Decided (option A): the hold reads the last CH sent on every tick, not only when it arms; any CH 0 sent during the hold, the tolerance band's included, ends it, and the cutoff takes effect on the next tick that reaches the hold (CS 10, PWM paused). This replaces two statements of that paragraph: "Every tick of the hold re-reads only the latch (it clears if the request rises above cold plus hysteresis), the flame, hot water and the burn age" (it also re-reads the last CH sent), and "a band stop that takes effect during the cold hold sends CH 0 by its own rule, and the cold hold then keeps only CS and PWM until its clock ends" (the band's CH 0 now ends the cold hold on the next tick). In continuous mode both waits use the same clock. In PWM the band counts from the first ignition of the ON phase and the cold hold from the last flame-on edge, so after a relight inside an ON phase the band can stop first. The band sends CH 0 at that moment in either option, so this does not shorten the burn; it only brings CS 10 and the PWM pause forward. How often it happens is not measured. Not chosen (option B): a reset call in the three stop paths; those paths are not compiled in the host harness and a fourth stop path would need the same call. Proof and its limit: `tests/test_sat_cold_cut_min_burn.py`, case `test_a_stop_path_during_the_wait_ends_it`, red on the first implementation and green on the fix; that test plays the stop path (a driver tick that sends CS 10 and CH 0), it does not compile the real fault, valves-closed and summer paths, which are bench cases. The harness uses the real `satColdCutSourceWaits()` and the real `satGetEffectiveHeatingSource()` for every source (gas boiler, AUTO, heat pump, hybrid); the shared PWM harness stubs the predicate as a gas boiler. The PWM ON-phase arming condition that the ADR's Must still names is left out under register entry 691 (no host case goes red without it). The ADR file itself is unchanged.

- **[ADR-379: The frost guard also acts while a connected thermostat asks for no heat (amends ADR-294 and ADR-334)](ADR-379-the-frost-guard-also-acts-while-a-connected-thermostat-asks-for-no-heat-amends-adr-294-and-adr-334.md)** 🆕 *(Accepted 2026-12-23, amends ADR-294 and ADR-334)*  
  Guideline-level (ADR-080). At 6 C or lower the guard asks for 30 C when no request for heat reaches the boiler, also with a thermostat connected or a user CS= below 8; it reads the thermostat's own frames, lets go as soon as the thermostat asks for heat, and uses its room temperature as the last source (TASK-3772).
  **Amended by ADR-381** (Accepted 2026-12-23): also with SAT in control, when SAT asks for no heat.
  **Amended by ADR-398** (Accepted 2026-12-24): two more REST fields, a user CS= below 8 is answered within 5 s, and a room temperature of exactly 0.0 from the thermostat is ignored.

- **[ADR-381: The frost guard also acts while SAT is in control and asks for no heat (amends ADR-379)](ADR-381-the-frost-guard-also-acts-while-sat-is-in-control-and-asks-for-no-heat-amends-adr-379.md)** 🆕 *(Accepted 2026-12-23)*  
  Guideline-level (ADR-080). At 6 C or colder SAT sends CS=30 and CH=1 when it asks for no heat itself (cold cutoff, tolerance band, summer simmer, closed valves); a boiler fault and a hot water draw go first. SAT stays the only sender.

- **[ADR-344: A boiler fault ends a SAT hand-back, and the frost guard stays off during the fault stop (amends ADR-333 and ADR-334)](ADR-344-a-boiler-fault-ends-a-sat-hand-back-and-the-frost-guard-stays-off-during-the-fault-stop-amends-adr-333-and-adr-334.md)** 🆕 *(Accepted 2026-12-12, amends ADR-333 and ADR-334)*  
  Guideline-level (ADR-080), host test in TASK-3386. Robert, entries 656 (Q-FAULTORDER2 = A) and 658: while SAT is enabled and the boiler fault bit is set, a running outside-temperature or flow hand-back ends and SAT sends CH=0 and CS=10; the frost guard sees SAT as the owner and stays off, also at 6 C or lower (same direction as entry 639). When the bit clears and the value is still missing, SAT hands back again. Built through the entry-629 path (the flag is cleared), never with the flag kept set (two senders on MsgID 1 and CH). Release 2.0.0. OpenTherm-loss hand-back (entry 647) and SAT off unchanged.
- **[ADR-345: The location is stored in settings.ini at 4 decimals, about 11 m, so every recorded copy rounds to the same 0.1-degree cell (amends ADR-336 and ADR-318)](ADR-345-the-location-is-stored-in-settings-ini-at-4-decimals-about-11-m-so-every-recorded-copy-rounds-to-the-same-0-1-degree-cell-amends-adr-336-and-adr-318.md)** 🆕 *(Accepted 2026-12-18, Robert, interactive: "Accepteren met 4 decimalen, na tweede lezer (Aanbevolen)", amends ADR-336 and ADR-318)*  
  Guideline-level (ADR-080), host tests of TASK-3423 (P4B_ rows) and TASK-3341. Coordinator 2026-12-12 after the architect's second read of TASK-3423: a 5-decimal file text made the snapshot disagree with the other records for 208 of 54,002 UI values (|lon| >= 128.15), and a pair that disagrees pins the location finer than 0.1 degree. 4 decimals reads back as the same text for every value up to 180; with fix (a) every path agrees (0 of 200,000 six-decimal inputs; 2 decimals 4.93 %). The gateway keeps 11 m from REST or MQTT writers instead of about 1 m; Open Question 1 asks Robert whether to round every write to 2 decimals instead.
- **[ADR-346: While the location opt-out is set, every place write is ignored on every path, and only an explicit ui_locationoptout=false ends it (amends ADR-336 and ADR-318)](ADR-346-while-the-location-opt-out-is-set-every-place-write-is-ignored-on-every-path-and-only-an-explicit-ui-locationoptout-false-ends-it-amends-adr-336-and-adr-318.md)** 🆕 *(Accepted 2026-12-18; the rule is on dev, see the ADR; amends ADR-336 and ADR-318)*  
  Guideline-level (ADR-080), host test `tests/test_location_setting_3341.py`. The architect's rule, adopted by the coordinator 2026-12-12 (TASK-3341 commit acc3a3948): one gate (`locationPlaceBlocked`) for REST, MQTT, the ini reader and the web UI; an automation or a retained MQTT command no longer ends a deliberate opt-out, starts a weather fetch or resyncs the device record; the web UI posts `ui_locationoptout=false` before the place.
- **[ADR-347: A boiler fault is a fourth full heating-off: the fault stop pauses PWM and sends the configured maximum modulation (amends ADR-323)](ADR-347-a-boiler-fault-is-a-fourth-full-heating-off-the-fault-stop-pauses-pwm-and-sends-the-configured-maximum-modulation-amends-adr-323.md)** 🆕 *(Accepted 2026-12-12, amends ADR-323)*  
  Guideline-level (ADR-080), host tests in TASK-3386. Sergeant D entries 641 (Q-FAULTMM1 = A) and 642 (Q-FAULTPWM1 = A): while the boiler fault bit is set SAT sends CS=10, the configured maximum modulation and CH=0, and pauses PWM through `satPwmPauseOnHeaterOff()` like the cold cutoff, valves closed and summer simmer (ADR-323); a fault in continuous ends in continuous, a restart during the fault comes back in continuous (entry 594), hot water keeps priority (entry 643). Release 2.0.0 (entry 625). Accepted by Robert 2026-12-12 (interactive).
- **[ADR-352: SAT ships no 7-day curve advice: the advice of ADR-310 and the reset command of ADR-331 are removed (supersedes ADR-310 and ADR-331)](ADR-352-sat-ships-no-7-day-curve-advice-the-advice-of-adr-310-and-the-reset-command-of-adr-331-are-removed-supersedes-adr-310-and-adr-331.md)**: Accepted 2026-12-18. Robert dropped the 5.1.0 advice (register entry 674) and chose to remove the shipped advice as well (entry 675); ADR-310 and ADR-331 are Superseded; the self-tune, its shape chain, curve_recommendation and the sat_curve_rec_* strings stay. Removal task TASK-3483.
- **[ADR-353: Remote telemetry upload retries with backoff up to half of the buffer time, per-unit random jitter, a spread after recovery and a rate-limited catch-up (amends ADR-317)](ADR-353-remote-telemetry-upload-retries-with-backoff-up-to-half-of-the-buffer-time-per-unit-random-jitter-a-spread-after-recovery-and-a-rate-limited-catch-up-amends-adr-317.md)**: Proposed 2026-12-17. Retry schedule with backoff up to half of the buffer time, per-unit jitter, a spread after server recovery and a rate-limited catch-up (TASK-3516).  
  **Amended by ADR-418** (Accepted 2026-12-26): rule 2, the row for a 400: the waits after the first and the second refusal are 5 to 6 and 9 to 10 minutes. It changes no other wait.
  **Amended by ADR-419** (Accepted 2026-12-26): rules 1, 2 and 9: every wait is at most 10 minutes, the calculation per buffer goes away, and Retry-After is not read.

- **[ADR-419: No wait of the remote telemetry upload is longer than 10 minutes (amends ADR-353 and ADR-317)](ADR-419-no-wait-of-the-remote-telemetry-upload-is-longer-than-10-minutes-amends-adr-353-and-adr-317.md)** 🆕 *(Accepted 2026-12-26)*  
  Guideline-level (ADR-080). The regular check goes from 15 to 10 minutes; the random part stays below the maximum.
- **[ADR-354: OT engine runs in its own FreeRTOS task above loop and async_tcp, woken by the OpenTherm interrupts](ADR-354-ot-engine-runs-in-its-own-freertos-task-above-loop-and-async-tcp-woken-by-the-opentherm-interrupts.md)**: Proposed 2026-12-18. Proposal, no release decided; see the ADR.
- **[ADR-355: OpenTherm TX frames are generated by the RMT peripheral on the ESP32-S3 instead of per-edge timer interrupts](ADR-355-opentherm-tx-frames-are-generated-by-the-rmt-peripheral-on-the-esp32-s3-instead-of-per-edge-timer-interrupts.md)**: Accepted 2026-12-18. The RMT peripheral sends the OT-Direct frames, spike first, release 2.0.0; see the ADR.
- **[ADR-432: OpenTherm interrupt code that gains nothing from IRAM runs from flash (amends ADR-355)](ADR-432-opentherm-interrupt-code-that-gains-nothing-from-iram-runs-from-flash-amends-adr-355.md)** 🆕 *(Accepted 2026-12-30)*  
  Guideline-level (ADR-080). For TASK-3686. The end-of-frame code of the RMT transmitter and the receive code move from internal memory to flash, about 485 bytes, because those interrupts wait during a flash write anyway. The timer transmitter stays in IRAM. To be measured apart before it lands.
- **[ADR-356: An OpenTherm stall hands the bus to the thermostat through the OTGW32 bypass relay](ADR-356-an-opentherm-stall-hands-the-bus-to-the-thermostat-through-the-otgw32-bypass-relay.md)**: Proposed 2026-12-18. Proposal, no release decided; see the ADR.
- **[ADR-357: Combo board: DIYLESS OpenTherm shields on a LOLIN S3 Mini as a selectable OT-Direct board profile (amends ADR-127, ADR-158 and ADR-201)](ADR-357-combo-board-diyless-opentherm-shields-on-a-lolin-s3-mini-as-a-selectable-ot-direct-board-profile-amends-adr-127-adr-158-and-adr-201.md)**: Accepted 2026-12-17 (Robert: C + E1 + G3, plus the module type from eFuse). From PR 716: `boardmode` value 4 backed by a board-profile table in boards.h, TASK-1730 default kept for a LOLIN module without a PIC, OTGW32-only drives (relay GPIO47, step-up GPIO10) gated per profile. Options open for Robert (TASK-3527).
  **Note (2026-12-22): the boot capture was not made.** The Verification of ADR-357 asks for a logic capture of the first 2 s of boot on D1, D2 and D7. Robert waived it (interactive 19:20, 2026-12-22, option 2A: "A: capture vervalt (waiver)"; full text in TASK-3526). What the pulses at power-on do on the boiler line is therefore not measured, and the check of Decision 7 that rests on this capture has no measurement behind it.
- **[ADR-358: OT-Direct discovery mode probes the boiler's Data-IDs in thermostat slots, remembers the answers and polls what the thermostat never asks](ADR-358-ot-direct-discovery-mode-probes-the-boiler-s-data-ids-in-thermostat-slots-remembers-the-answers-and-polls-what-the-thermostat-never-asks.md)**: Accepted 2026-12-18. OTGW32 gateway mode only, off by default, 30 minutes of passive learning first; see the ADR.  
  **Amended by ADR-440** (Accepted 2027-01-02): MsgID 93, 94 and 95 are no candidates for the probe, because one answer at position 0 says nothing about a text.
- **[ADR-359: SAT floors the no-return start-up window before the flame like the other pre-flame paths (amends ADR-332 and entry 263)](ADR-359-sat-floors-the-no-return-start-up-window-before-the-flame-like-the-other-pre-flame-paths-amends-adr-332-and-entry-263.md)**: Accepted 2026-12-18. The floor of the other pre-flame paths also applies in the no-return window (higher of the cold setpoint and the user value); Robert chose interpretation 2; amends ADR-332; see the ADR.
- **[ADR-360: In OT-Direct master mode a TT= or TC= override is answer state while a thermostat is served and a write to the boiler when none is (amends ADR-223)](ADR-360-in-ot-direct-master-mode-a-tt-or-tc-override-is-answer-state-while-a-thermostat-is-served-and-a-write-to-the-boiler-when-none-is-amends-adr-223.md)**: Proposed 2026-12-18. In OT-Direct master mode a TT= or TC= override is answer state (MsgID 9 and 100 read answers, no write of MsgID 16 and 100) while a thermostat frame was seen in the last 30 s, and keeps the write to the boiler while none is; the release rule of ADR-223 also runs on the master write of MsgID 16. Push setpoint and Follow thermostat setpoint work in master mode (Robert, 2026-12-18). Amends ADR-223 point 4. The served signal is the 3 s OT-Direct presence state; the override is forgotten when the thermostat goes away (A3).  
  **Amended by ADR-376** (Accepted 2026-12-23): master mode with a connected thermostat no longer exists, so its point 3 no longer applies.
- **[ADR-361: The web UI fonts load from the OTGW site, with the system fonts as fallback (amends ADR-318 and ADR-362)](ADR-361-the-web-ui-fonts-load-from-the-otgw-site-with-the-system-fonts-as-fallback-amends-adr-318-and-adr-362.md)**: Accepted 2026-12-18 (Robert, interactive 12:38). LittleFS is full; the three OFL fonts (about 69 KiB of v2.html.gz) move to https://otgw.vandenbreemen.net/fonts/, and without internet the system fonts show (Robert, interactive 11:19, "A) ... met een terugval optie naar b)"). The browser asks GitHub for the fonts on every page load. TASK-3570.
- **[ADR-362: Language packs that do not fit on LittleFS are fetched by the browser from GitHub Pages, after the user chooses them (amends ADR-219 and ADR-318)](ADR-362-language-packs-that-do-not-fit-on-littlefs-are-fetched-by-the-browser-from-github-pages-after-the-user-chooses-them-amends-adr-219-and-adr-318.md)**: Accepted 2026-12-18 (Robert, interactive 10:04). LittleFS had 4 KiB headroom, so the Italian pack broke the build; Robert chose remote packs ("C") and consent by the menu choice ("A"), both interactive. i18n/packs.json lists local and remote packs; the release flow publishes remote ones at releases/<tag>/i18n/ on Pages. TASK-3566.
  **Amended by ADR-401** (Accepted 2026-12-24): the page may also call the collection point for the registration.
  **Amended by ADR-428** (Accepted 2026-12-27): without an own choice the page follows the browser language, also for a remote pack.
- **[ADR-436: All language packs come from GitHub Pages and none is on the gateway any more (amends ADR-362, ADR-219 and ADR-428)](ADR-436-all-language-packs-come-from-github-pages-and-none-is-on-the-gateway-any-more-amends-adr-362-adr-219-and-adr-428.md)** 🆕 *(Accepted 2026-12-30)*  
  Guideline-level (ADR-080). Proposed for TASK-3969. Dutch, German and Greek move to GitHub Pages like the other 18; a stored choice stays; the packs go online before the release is public.
- **[ADR-428: Without an own choice the web page follows the browser language, also for a pack from GitHub Pages, and an own choice is always kept (amends ADR-362)](ADR-428-without-an-own-choice-the-web-page-follows-the-browser-language-also-for-a-pack-from-github-pages-and-an-own-choice-is-always-kept-amends-adr-362.md)** 🆕 *(Accepted 2026-12-27)*  
  An Italian browser gets Italian without a choice in the menu. Only an own choice is kept in the browser, at once, and it goes first (TASK-3912).

- **[ADR-363: An OTGW32 tries wired Ethernet first at every boot with a 5 s wire-loss fallback to WiFi (amends ADR-335 and ADR-127)](ADR-363-an-otgw32-tries-wired-ethernet-first-at-every-boot-with-a-5-s-wire-loss-fallback-to-wifi-amends-adr-335-and-adr-127.md)**: Accepted 2026-12-21 by Robert (interactive 10:41, "Accepteerr ADR 363"). Widens ADR-335 (wired first only without stored WiFi) to every boot, from his 2026-12-16 directive and answers (relayed from his CLI session, TASK-3339 commit 4fa93e2cd). Decided by him: release 2.0.0, flap rule 3 ETH_DISCONNECTED in 30 s, link-only probe before startWiFi with a 10 s DHCP wait. TASK-3339.
  **Amended by ADR-400** (Accepted 2026-12-24): when the cable is back without an address, one restart comes before the portal or the access point opens.
- **[ADR-364: An Ethernet link that stays up but passes no traffic is detected by the gateway probe and its witnesses and recovered in rising steps (amends ADR-258, ADR-261, ADR-330 and ADR-363)](ADR-364-an-ethernet-link-that-stays-up-but-passes-no-traffic-is-detected-by-the-gateway-probe-and-its-witnesses-and-recovered-in-rising-steps-amends-adr-258-adr-261-adr-330-and-adr-363.md)**: Accepted 2026-12-22 (Robert, interactive 12:35, "A. Eerst wifi, anders herstart (Recommended)"). While Ethernet is the active transport the existing dead-link rules judge the wire: a gateway probe bound to the Ethernet interface, armed after one answer, 8 unanswered probes and no witness mean dead; a record is written; recovery rises from the stored WiFi (the wire is then held) to a capped restart; an Ethernet-only restart was dropped because the library call cannot be bounded. The cause of the hang in TASK-3628 is unknown; host proof only, no cabled bench unit. Decided by Robert 2026-12-21 (DM 1584541320339525734, "A"): the WiFi values, about 8 minutes per step, restart allowed, at most 3 times. The unit stays on WiFi until a replug or a restart, an exception to "the wire wins" of ADR-363. TASK-3628.
  **Amended by ADR-382** (Accepted 2026-12-23): the armed check outlives a pulled cable, one more case for the counted restart, and an ARP answer arms the check on the wire.
  **Amended by ADR-399** (Accepted 2026-12-24): a gateway without memory that answers no web request restarts, without a chip reset or WiFi.
- **[ADR-367: What remote telemetry still records of a port 25238 command on OT-Direct is accepted, and the run on a unit moves after the first stable 2.x (amends ADR-302 decision 8 and ADR-312)](ADR-367-what-remote-telemetry-still-records-of-a-port-25238-command-on-ot-direct-is-accepted-and-the-run-on-a-unit-moves-after-the-first-stable-2-x-amends-adr-302-decision-8-and-adr-312.md)**: Proposed 2026-12-22, waits for Robert. Names the debug lines that still carry letters and numbers of a port 25238 command on OT-Direct (the whitelist does not remove them) and moves the decode on an OT-Direct unit to 2.1.0 (TASK-3393). The whitelist condition of ADR-312 does not change. TASK-3210.
  **Amended by ADR-385** (Accepted 2026-12-24): point 4 ends, the whitelist has no fixed release.
- **[ADR-368: Boards without PSRAM refuse an MQTT publish on total free heap instead of on the largest free block (amends ADR-167)](ADR-368-boards-without-psram-refuse-an-mqtt-publish-on-total-free-heap-instead-of-on-the-largest-free-block-amends-adr-167.md)**: Accepted 2026-12-23 (Robert: "ja, meer naar rc2"). Without PSRAM, a publish is refused below 23808 B free plus the packet, and the library limit goes to 2048 B, so MQTT keeps working with a split heap. The bench limit for the lowest free heap was hit on two rows; with PSRAM nothing changes. Code not on dev yet. TASK-3703.
- **[ADR-369: An OTGW32 waits up to 5 s for the cable at boot and leaves Ethernet off while the boot-loop guard is closed (amends ADR-363 and ADR-335)](ADR-369-an-otgw32-waits-up-to-5-s-for-the-cable-at-boot-and-leaves-ethernet-off-while-the-boot-loop-guard-is-closed-amends-adr-363-and-adr-335.md)**: Accepted 2026-12-22 (Robert, interactive 10:09, "Ja, accepteren (Recommended)"). The boiler control does not wait for the cable, a Classic does not change, and after two crashed boots Ethernet stays off until a power-off. TASK-3339.
  **Clarified by ADR-386** (Accepted 2026-12-24): the rule about port 80 is about the start; while running, our web server closes first.
- **[ADR-370: A DIYLESS board gets no software restart and no web update until the cause of its restart hang is known (amends ADR-357)](ADR-370-a-diyless-board-gets-no-software-restart-and-no-web-update-until-the-cause-of-its-restart-hang-is-known-amends-adr-357.md)**: Accepted 2026-12-22 (Robert, interactive 18:44, "Ja, accepteren (Recommended)"). One rule, `restartNeedsPowerCut()`, stops every planned restart and every update over the network on that board; other boards do not change.
- **[ADR-371: SAT continues a paused PWM after an OpenTherm loss as after the other two hand-backs (amends ADR-338)](ADR-371-sat-continues-a-paused-pwm-after-an-opentherm-loss-as-after-the-other-two-hand-backs-amends-adr-338.md)**: Accepted 2026-12-22 (Robert, 20:05, "2. Ja accepteer ADR 371"). Register entries 657 and 661 (Robert): the OpenTherm-loss hand-back pauses PWM like the outside-temperature and flow hand-backs, and a gateway restart during the loss comes back in continuous. One argument in `satOtLinkStep()`. TASK-3426, release 2.0.0.
- **[ADR-372: A silent or unconfigured W5500 is reset and set up again in place before WiFi or a gateway restart (amends ADR-364 and ADR-363)](ADR-372-a-silent-or-unconfigured-w5500-is-reset-and-set-up-again-in-place-before-wifi-or-a-gateway-restart-amends-adr-364.md)**: Accepted 2026-12-23 (Robert: "ja, accoord, accepteer adr 372"). The chip is pulsed and set up again with the driver installed, so OpenTherm and SAT keep running. Three triggers: bad registers (about 15 s), nothing received and the gateway silent (about 45 s), and the dead verdict of ADR-364 (about 8 minutes). WiFi and the counted restart stay as the safety net; a chip that reads bad is reset before the ADR-363 fall back. Not shown to end any field hang; no cabled bench unit. TASK-3628.
  **Amended by ADR-382** (Accepted 2026-12-23): the reset also runs with a link and no address while WiFi is in use.
  **Clarified by ADR-386** (Accepted 2026-12-24): without a stored WiFi the access point becomes the setup portal (TASK-3485).
  **Amended by ADR-400** (Accepted 2026-12-24): off the wire a restart may follow a failed reset with a good chip, once, when the cable has worked since the start.

- **[ADR-382: The W5500 is also reset when a cable has a link but no address while WiFi is in use, and a low heap no longer stops the check of the wire (amends ADR-372)](ADR-382-the-w5500-is-also-reset-when-a-cable-has-a-link-but-no-address-while-wifi-is-in-use-and-a-low-heap-no-longer-stops-the-check-of-the-wire-amends-adr-372.md)** 🆕 *(Accepted 2026-12-23)*  
  Guideline-level (ADR-080). An ARP answer of the gateway counts next to the ping, on the wire only. Link up without an address for 60 s gives one chip reset, then one per 15 minutes, without touching WiFi; the gateway is remembered over a pulled cable; on the wire the gateway ping also runs at low heap.
  **Amended by ADR-386** (Accepted 2026-12-24): an open portal no longer holds back the counted restart, a connected device does, up to 60 s after it left.
  **Amended by ADR-400** (Accepted 2026-12-24): section 1 point 6, a failed reset with a good chip is now followed by one restart.

- **[ADR-386: Only a device on the setup portal holds back the restart that repairs a dead cable connection (amends ADR-382)](ADR-386-only-a-device-on-the-setup-portal-holds-back-the-restart-that-repairs-a-dead-cable-connection-amends-adr-382.md)** 🆕 *(Accepted 2026-12-24)*  
  Guideline-level (ADR-080). An open setup portal no longer holds back the counted restart of ADR-382; only a device that is connected, or was in the last 60 s, does. Clarifies ADR-363, ADR-364, ADR-369 and ADR-372.
- **[ADR-399: On the cable, a gateway without memory that answers no web request restarts after 8 checks](ADR-399-on-the-cable-a-gateway-without-memory-that-answers-no-web-request-restarts-after-8-checks-amends-adr-364-and-adr-330.md)** 🆕 *(Accepted; amends ADR-364 and ADR-330)*  
  Under 4096 B, with web requests coming in and none answered at 8 checks in a row, the gateway restarts, at most 3 times without an hour of a working cable. A count of its own, so a closed page or one answer ends it. Robert, interactive 2026-12-24 18:54: "Herstart na 8 minuten (Recommended)".
  **Amended by ADR-403** (Accepted 2026-12-25): a web request counts only when MQTT cannot send either, and a refused request counts too.
- **[ADR-400: A cable that is back without an address gets one restart before the emergency network opens](ADR-400-a-cable-that-is-back-without-an-address-gets-one-restart-before-the-emergency-network-opens-amends-adr-363-adr-372-and-adr-382.md)** 🆕 *(Accepted; amends ADR-363, ADR-372 and ADR-382)*  
  Cable worked since the start, back in, no address: chip reset after 60 s, then one counted restart, then the emergency network. A cable that is really out keeps the rule of ADR-363. Robert, typed 2026-12-24 19:31: "Ik wil dat je reboot voordat je het nood netwerk aanzet." Accepted 20:06: "Ja, zo bouwen (Recommended)".
  **Amended by ADR-404** (Accepted 2026-12-25): a cable that was judged dead and is put back counts too.
- **[ADR-402: Our own copy of the W5500 driver of ESP-IDF, so one wrong frame length cannot stop reception on the cable](ADR-402-our-own-copy-of-the-w5500-driver-of-esp-idf-so-one-wrong-frame-length-cannot-stop-reception-on-the-cable.md)** 🆕 *(Accepted 2026-12-25)*  
  The driver in our core can go round without end after one wrong frame length. The firmware carries the repaired driver file of ESP-IDF v5.5.6 plus one line, as ADR-225 does for another file. Simulated on a laptop; the first proof on a real chip comes from a tester with a cable. Robert, interactive 2026-12-25 07:35: "In 2.0.0 vóór RC3 (Recommended)".
- **[ADR-403: A dead web page restarts the gateway only when MQTT cannot send either](ADR-403-a-dead-web-page-restarts-the-gateway-only-when-mqtt-cannot-send-either-amends-adr-330-and-adr-399.md)** 🆕 *(Accepted 2026-12-25; amends ADR-330 and ADR-399)*  
  With almost no memory, a web request without an answer counts only when MQTT is off, not connected or has no room for a value. A request that the web server refused counts too. For WiFi and the cable. Robert, interactive 2026-12-25 07:35: "Pagina én MQTT kapot (Recommended)", and 07:42: "Voor elk onbeantwoord verzoek (Recommended)".
- **[ADR-404: A cable that is put back after it was judged dead also gets the restart before the emergency network](ADR-404-a-cable-that-is-put-back-after-it-was-judged-dead-also-gets-the-restart-before-the-emergency-network-amends-adr-400.md)** 🆕 *(Accepted 2026-12-25; amends ADR-400)*  
  Pulling a dead cable and putting it back ended the restart of ADR-364, and ADR-400 left that cable out. Now ADR-400 applies from the moment it is put back. Robert, interactive 2026-12-25 08:19: "Taak voor 2.0.0".
- **[ADR-374: A user setting decides how SAT continues after a stop, in PWM or in continuous (amends ADR-323, ADR-338, ADR-347 and ADR-371)](ADR-374-a-user-setting-decides-how-sat-continues-after-a-stop-in-pwm-or-in-continuous-amends-adr-323-adr-338-adr-347-and-adr-371.md)**: Accepted 2026-12-23 (Robert, interactive 15:04, "2. ja"). Register entry 697 (Robert): an experimental setting, default PWM, for all seven stops; "continuous" starts the first heating tick after a stop in continuous. Nothing changes during a stop.

- **[ADR-219: Translate the web UI with a t() helper, English built in, NL and DE packs on LittleFS](ADR-219-translate-the-web-ui-with-a-t-helper-english-built-in-nl-and-de-packs-on-littlefs.md)** 🆕 *(Accepted)*  
  Browser-language detection with a per-browser override (`otgw.lang`), English per-key fallback, NL/DE gzipped on LittleFS, later languages from jsDelivr pinned with SRI; web UI and settings help only, contracts stay English (TASK-1689).

- **[ADR-220: Language packs use the i18next v4 JSON file format; Weblate opens once NL and DE run (amends ADR-219)](ADR-220-language-packs-use-the-i18next-v4-json-file-format-weblate-opens-once-nl-and-de-run-amends-adr-219.md)** 🆕 *(Accepted)*  
  Packs in `i18n/` as i18next v4 JSON (`{{name}}`, CLDR plural suffixes), read by the project's own `t()` (no library); Hosted Weblate (libre plan) after NL and DE run (TASK-1689).

- **[ADR-221: Language packs may be gzipped on LittleFS (amends ADR-194 for language packs only)](ADR-221-language-packs-may-be-gzipped-on-littlefs-amends-adr-194-for-language-packs-only.md)** 🆕 *(Accepted)*  
  `nl.json.gz`/`de.json.gz` served with `Content-Encoding: gzip` and an ETag like the ADR-215 pages; ADR-194's no-gzip rule stands for every other asset (TASK-1689).
- **[ADR-247: The settings help and the built-in replay fixture may be stored deflated in firmware flash (amends ADR-194)](ADR-247-the-settings-help-and-the-built-in-replay-fixture-may-be-stored-deflated-in-firmware-flash-amends-adr-194.md)** 🆕 *(Accepted)*  
  `/settings-help.json` as a gzip PROGMEM array sent with `Content-Encoding: gzip`, the built-in replay fixture deflated and inflated once with the ROM tinfl while a replay runs; about 22 KB of flash (TASK-1955).
  **Amended by ADR-421** (Accepted 2026-12-26): the 512-byte line buffer of the replay is a second heap buffer that lives only while a replay runs, freed only when the replay ends.

- **[ADR-421: The line buffer of the OpenTherm replay lives on the heap only while a replay runs (amends ADR-247 and ADR-053)](ADR-421-the-line-buffer-of-the-opentherm-replay-lives-on-the-heap-only-while-a-replay-runs-amends-adr-247-and-adr-053.md)** 🆕 *(Accepted 2026-12-26)*  
  The line buffer of the replay (512 bytes, static in every image) is allocated when a replay starts and freed when it ends (TASK-3767). Without memory for it the replay does not start.

- **[ADR-222: On boards without PSRAM BLE starts off and warns when the user enables it](ADR-222-on-boards-without-psram-ble-starts-off-and-warns-when-the-user-enables-it.md)** 🆕 *(Accepted)*  
  No-PSRAM boards default BLE off with no dialog at boot; the stability warning appears once when the user switches BLE on, and only an accepted warning stores BLE on with the ack. Supersedes ADR-169 (TASK-1693).

- **[ADR-257: On boards without PSRAM BLE cannot be switched on; the firmware refuses it and the warning is gone (supersedes ADR-222)](ADR-257-on-boards-without-psram-ble-cannot-be-switched-on-the-firmware-refuses-it-and-the-warning-is-gone-supersedes-adr-222.md)** 🆕 *(Proposed, supersedes ADR-222)*  
  User Decision (Robert, 2026-11-18, option A, TASK-2025): without PSRAM the scanner never starts (`bleActive()` needs PSRAM), every write of `SATbleenable=true` is refused (REST answers 409), a stored true is cleared once, and the web UI shows "BLE needs PSRAM" instead of the "Enable anyway" warning. On .61 the accepted warning let BLE starve the heap and hang the unit.
- **[ADR-365: The BLE scanner starts only when it is used (amends ADR-257)](ADR-365-the-ble-scanner-starts-only-when-it-is-used-amends-adr-257.md)**: Accepted 2026-12-23 (Robert). On boards with PSRAM the scanner starts only when a sensor was chosen or a search was started since the last restart. BLE costs about 48 kB of internal heap (bench, beta.706).
- **[ADR-395: A search for Bluetooth sensors starts only with 72,000 B of free memory (amends ADR-365)](ADR-395-a-search-for-bluetooth-sensors-starts-only-with-72-000-b-of-free-memory-amends-adr-365.md)**: Accepted 2026-12-24. The limit of 60,000 B leaves too little room for one web request after the start.

- **[ADR-223: OT-Direct gateway mode answers a TT= or TC= override to the thermostat only, like the PIC](ADR-223-ot-direct-gateway-mode-answers-a-tt-override-to-the-thermostat-only-like-the-pic.md)** 🆕 *(Accepted)*  
  In gateway mode TT= and TC= are answered on the thermostat's MsgID 9/100 reads only, with no gateway WRITE 16/100 to the boiler, and released by the PIC rule once MsgID 9 was read; master mode unchanged; TC= per Sergeant D entry 286 (TASK-1733).
  **Amended by ADR-360** (Accepted 2026-12-19): in OT-Direct master mode point 4 holds only while no thermostat is served (the 3 s OT-Direct presence state); with a thermostat served a TT= or TC= override is answer state, as in gateway mode.

- **[ADR-224: OT-Direct gateway mode reads the return temperature in a supported thermostat slot and answers that read from the boiler cache](ADR-224-ot-direct-gateway-mode-reads-the-return-temperature-in-a-supported-thermostat-slot-and-answers-that-read-from-the-boiler-cache.md)** 🆕 *(Accepted)*  
  In OT-Direct gateway mode the gateway swaps one frequent supported thermostat read for its own MsgID 28 read every 30 s while SAT is on and no valid MsgID 28 arrived for 30 s, and answers the thermostat from the cache (TASK-1759, Sergeant D entries 290-291).
  **Amended by ADR-383** (Accepted 2026-12-23): the slot also reads MsgID 25, first and with its own 30 s, also during a hand-back.
  **Amended by ADR-422** (Accepted 2026-12-26): reads of MsgID 28 stop after three Unknown-DataID answers in a row instead of at the stored mark, and questions with an index are never replaced.  
  **Amended by ADR-440** (Accepted 2027-01-02): the slot of a supported thermostat question may also carry an own read of an identity MsgID, also while SAT is off; the maximum of two replaced questions per 30 s is shared, and the reads of 25 and 28 go first.

- **[ADR-383: OT-Direct gateway mode also reads the flow temperature in a supported thermostat slot while SAT is on (amends ADR-224)](ADR-383-ot-direct-gateway-mode-also-reads-the-flow-temperature-in-a-supported-thermostat-slot-while-sat-is-on-amends-adr-224.md)** 🆕 *(Accepted 2026-12-23)*  
  Guideline-level (ADR-080). The slot of ADR-224 also reads MsgID 25, before MsgID 28 and with its own 30 s, also while SAT has handed the boiler back. A PIC board does not change.
  **Amended by ADR-422** (Accepted 2026-12-26): no own read of MsgID 25 while the thermostat asked it in the last 45 s, a new try after 10 s while SAT still has a fresh value, and both reads stop after three Unknown-DataID answers in a row instead of at the stored mark.  
  **Amended by ADR-440** (Accepted 2027-01-02): the slot of a supported thermostat question may also carry an own read of an identity MsgID, also while SAT is off; the maximum of two replaced questions per 30 s is shared, and the reads of 25 and 28 go first.

- **[ADR-422: The gateway's own read of the flow temperature waits 45 s for the thermostat, tries again after 10 s and stops after three Unknown-DataID answers (amends ADR-383 and ADR-224)](ADR-422-the-gateway-s-own-read-of-the-flow-temperature-waits-45-s-for-the-thermostat-tries-again-after-10-s-and-stops-after-three-unknown-dataid-answers-amends-adr-383-and-adr-224.md)** 🆕 *(Accepted 2026-12-26)*  
  Guideline-level (ADR-080). The thermostat goes first for MsgID 25, a lost answer is tried again sooner, one wrong Unknown-DataID no longer stops the reads for good, and questions with an index are never replaced.  
  **Amended by ADR-440** (Accepted 2027-01-02): the slot of a supported thermostat question may also carry an own read of an identity MsgID, also while SAT is off; the maximum of two replaced questions per 30 s is shared, and the reads of 25 and 28 go first.

- **[ADR-229: OT-Direct gateway mode rewrites MsgID 0 bits 1, 2, 4, 5 and 6 of the relayed thermostat status like the PIC](ADR-229-ot-direct-gateway-mode-rewrites-msgid-0-bits-1-2-4-5-and-6-of-the-relayed-thermostat-status-like-the-pic.md)** 🆕 *(Accepted)*  
  In gateway mode the relayed thermostat MsgID 0 gets bits 0, 1, 2, 4, 5 and 6 by the PIC readstatus rule (gateway.asm:2712-2742): HW=0/1 (or a DHW push) sets bit 1, CE= sets bit 2 while a CL= level is held, H2= sets bit 4 while a C2= setpoint is held, SM=1 and BW=1 force bits 5 and 6; bit 0 stays as ADR-208. User Decision (Robert): 'Like the PIC: new ADR'. Supersedes ADR-208. Gate: host test on the real relay block (TASK-1805).

- **[ADR-410: The own status frame of OT-Direct follows the same rule for its bits as the relayed one (amends ADR-229)](ADR-410-the-own-status-frame-of-ot-direct-follows-the-same-rule-for-its-bits-as-the-relayed-one-amends-adr-229.md)** 🆕 *(Accepted 2026-12-26)*  
  Without a thermostat the gateway makes the status message itself. A `CL=` value now also sets the cooling bit and a `C2=` value the CH2 bit there, until `CE=0` or `H2=0`, from the same function as for the thermostat's message. Gate: `tests/test_otd_cool_ch2_defaults.py` (TASK-3877).

- **[ADR-241: OT-Direct master mode relays the thermostat's writes to the boiler in the next free master slot and returns the boiler's answer (amends ADR-066)](ADR-241-ot-direct-master-mode-relays-the-thermostat-s-writes-to-the-boiler-in-the-next-free-master-slot-and-returns-the-boiler-s-answer-amends-adr-066.md)** 🆕 *(Superseded by ADR-376)*  
  Guideline-level (ADR-080). In master mode a thermostat WRITE_DATA of any ID except 1, 16 and 24 goes to the boiler in the next free master slot, ahead of the ring and the schedule, and the thermostat gets the boiler's own answer; a user write override wins; MsgID 1, 8 and 14 keep the local echo while SAT owns the setpoint; reads stay cache-answered. Spec v4.2 :1097-1098 lifts the 400 ms answer limit for a gateway. User Decision (Robert, 2026-11-11): 'Forward to the boiler' (TASK-1812).

- **[ADR-243: OT-Direct master mode keeps the thermostat interface on by default (bEnableSlave true, amends ADR-066)](ADR-243-ot-direct-master-mode-keeps-the-thermostat-interface-on-by-default-benableslave-true-amends-adr-066.md)** 🆕  
  Guideline-level (ADR-080). Corrects ADR-066's stated default: `bEnableSlave` defaults to true, as the code (OTDirecttypes.h:114) and the settings help already have it, so a master-mode unit answers a thermostat on its slave port like the PIC; no code change, no migration. User Decision (Robert, DM 1571432519373557801, 2026-11-15): A (TASK-1953).

- **[ADR-225: Raise the ESP32-S3 IPC task stack to at least 1280 B by rebuilding the Arduino framework libs with a custom sdkconfig](ADR-225-raise-the-esp32-s3-ipc-task-stack-to-at-least-1280-b-by-rebuilding-the-arduino-framework-libs-with-a-custom-sdkconfig.md)** 🆕 *(Proposed)*  
  Rebuild the Arduino framework libraries with a custom sdkconfig so the ipc0/ipc1 task stacks are at least 1280 B, the fix for the rare boot panic (TASK-1763).
- **[ADR-387: Unused parts of libraries are left out of the image with small stubs or checked patches](ADR-387-unused-parts-of-libraries-are-left-out-of-the-image-with-small-stubs-or-checked-patches.md)** 🆕 *(Accepted)*  
  Stubs for prebuilt libraries and checked patches for the others take out PPP, NAPT, the I2C slave driver, hidden setup pages and more.
- **[ADR-392: The ring buffer code runs from flash and unused flash chip drivers are left out by linker options](ADR-392-the-ring-buffer-code-runs-from-flash-and-unused-flash-chip-drivers-are-left-out-by-linker-options.md)** 🆕 *(Accepted)*  
  Frees about 8.5 KB of internal memory without copying framework code: one object file is linked by itself, and ten linker options leave out drivers for flash chips that no board has.
- **[ADR-426: The code of malloc and free runs from flash while the firmware only scans over Bluetooth (extends ADR-373)](ADR-426-the-code-of-malloc-and-free-runs-from-flash-while-the-firmware-only-scans-over-bluetooth-extends-adr-373.md)** 🆕 *(Deprecated 2026-12-27)*  
  All code of `libheap.a` goes to flash, and `scripts/check_heap_flash.py` refuses an image that could need it during a flash write; the firmware only scans over Bluetooth. The measured cost, about 6 % of one core under load, passes the limit of 1 %; Robert withdrew it, and the change is not in the firmware. TASK-3906.
- **[ADR-424: FreeRTOS functions that no interrupt uses run from flash (extends ADR-373)](ADR-424-freertos-functions-that-no-interrupt-uses-run-from-flash-extends-adr-373.md)** 🆕 *(Deprecated 2026-12-28)*  
  The 164 functions of ESP-IDF's own list go to flash, the rest stays in internal memory, and `scripts/check_freertos_flash.py` checks every image. The build with it was up to 21 % slower than RC4 on an OTGW32, its share not measured apart; Robert withdrew it, and the change is not in the firmware. TASK-3905.
- **[ADR-425: The tables of the connection measurement live on the heap only while it measures (amends ADR-053)](ADR-425-the-tables-of-the-connection-measurement-live-on-the-heap-only-while-it-measures-amends-adr-053.md)** 🆕 *(Accepted 2026-12-27)*  
  The two tables of the connection measurement exist only while it measures. In test builds the table of the REST requests is made at the first question for it. TASK-3755.
- **[ADR-373: Link with a generated copy of the linker script and give unused BLE code memory to the heap on boards without PSRAM](ADR-373-link-with-a-generated-copy-of-the-linker-script-and-give-unused-ble-code-memory-to-the-heap-on-boards-without-psram.md)**: the build makes its own copy of the framework's linker script, so that a board without PSRAM can add the unused BLE code memory (about 16 KB, calculated) to the heap at boot; a framework update stops the build until somebody has looked at the change.

- **[ADR-226: Use acorn and eslint-scope as test-only dependencies for a parser-based undefined-name gate on the web UI](ADR-226-use-acorn-and-eslint-scope-as-test-only-dependencies-for-a-parser-based-undefined-name-gate-on-the-web-ui.md)** 🆕 *(Accepted)*  
  acorn 8.19.0 (MIT) and eslint-scope 9.1.2 (BSD-2-Clause), pinned in tests/webui/package.json, back tests/webui/v2-undefined-names.test.mjs: every unresolved name in v2.js must be a listed browser global. Test-only, never in the firmware or LittleFS (TASK-1769).

- **[ADR-228: SAT heating curve self-tune splits the signal into warm-up and floating phases and changes the coefficient only when both agree](ADR-228-sat-heating-curve-self-tune-splits-the-signal-into-warm-up-and-floating-phases-and-changes-the-coefficient-only-when-both-agree.md)** 🆕 *(Accepted)*  
  Each signal tick goes to the warm-up phase (|PID error| > 0.1 C, thermo-nova DEADBAND) or the floating phase; each phase has its own tick-weighted 3-day mean with the +-1.0 C rule, and the coefficient moves 0.1 only when both phases say the same way (Sergeant D entries 302-304). Partly supersedes ADR-205 (decisions 1 and 3); a phase without data decides alone (Q-1787e, entry 305), overshoot ticks count as warm-up (Q-1787f, entry 306). Gate: tests/test_sat_curve_selftune.py (TASK-1796).
  **Amended by ADR-319**: a day-part agreement is added next to the phase agreement; the phase rule stays.

- **[ADR-230: SAT heating curve self-tune: the floating phase needs one hour of data to vote (amends ADR-228)](ADR-230-sat-heating-curve-self-tune-the-floating-phase-needs-one-hour-of-data-to-vote-amends-adr-228.md)** 🆕 *(Accepted)*  
  The floating phase votes only with at least 1 hour of data (ticks times the control interval, SAT_CT_FLOAT_MIN_MS) in the window; with less the warm-up phase decides alone (Sergeant D entries 313, 315; TASK-1816). The PWM-hours rule (entry 316) gets its own ADR (TASK-1817). Gate: tests/test_sat_curve_selftune.py.

- **[ADR-231: SAT heating curve self-tune: PWM ticks on a gas boiler count for the warm-up phase; hybrid and heat pump PWM hours are logged, not used](ADR-231-sat-heating-curve-self-tune-pwm-ticks-on-a-gas-boiler-count-for-the-warm-up-phase-hybrid-and-heat-pump-pwm-hours-are-logged-not-used.md)** 🆕 *(Proposed)*  
  On a gas boiler a tick in SAT PWM goes to the warm-up phase whatever the PID error and is not excluded for PWM (Sergeant D entries 316, 318); heat pumps and hybrids keep the pwm exclusion (entries 205, 319). Amends ADR-205 decision 2 and ADR-228 decision 1. Open: Q-1817c, whether flame_off and min_mod also skip a gas PWM tick (TASK-1817).
- **[ADR-434: The self-tune does not count ticks without heat demand while the room is more than 0.3 C too warm (amends ADR-231)](ADR-434-the-self-tune-does-not-count-ticks-without-heat-demand-while-the-room-is-more-than-0-3-c-too-warm-amends-adr-231.md)** 🆕 *(Accepted 2026-12-30)*  
  Guideline-level (ADR-080). For TASK-3948 (entries 714 and 718). An own reason, judged on SAT's own CH and not on the flame. The first limit was 1.0 C; a model of one house showed that it does not solve the setback.

- **[ADR-235: SAT sends CS= on change with a 30 s repeat (supersedes the CS part of ADR-207 and ADR-203)](ADR-235-sat-sends-cs-on-change-with-a-30-s-repeat-supersedes-the-cs-part-of-adr-207-and-adr-203.md)** 🆕 *(Proposed)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_sat_cmd_cache.py`). CS= goes out when its 0.1-rounded value changes and is repeated every 30 s while unchanged, on raw `millis()` in the loop, inside the PIC's ~63 s expiry (Sergeant D entries 334, 335); a dropped CS= is retried after 5 s with its own value; the PIC keepalive shares the stamp; the no-return start-up flood keeps its 2 s cadence (open question). MM/TP/CH stay as ADR-207 (TASK-1924).

- **[ADR-236: SAT leaves PWM for continuous only when the flow stays at least 3.0 C under the request for 180 s, thermo-nova's underheat exit](ADR-236-sat-leaves-pwm-for-continuous-when-the-flame-is-on-and-the-request-stays-above-the-flow-for-60-s-replaces-the-thermo-nova-underheat-exit.md)** 🆕 *(Accepted)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_sat_overshoot_sustain.py`). Sergeant D, entry 448 (Q-342b answer D): while PWM is ON and there is heating demand (no flame check, as thermo-nova), SAT goes to continuous only after flow <= request - 3.0 C for 180 s (thermo-nova heating_control.py:331-354). Replaces his entry-342 60 s rule, which looped 3-4 times per night burn on indigo_light (replay 0 with this rule). With ADR-254 (2.0 C / 60 s in) the hysteresis is 2.0 C in, 3.0 C out. Amended by ADR-297 (entries 456 and 463: the 180 s flame gate on this exit; at-max keeps only the start gate).
  **Amended by ADR-297** (Accepted 2026-11-25, entry 456): the 180 s underheat count starts only once the flame has burned 180 s. The file name still carries the old 60 s title; the title and text are current.
  **Partly replaced by ADR-305** (Accepted 2026-11-28): the ADR-252 start gate no longer exists; the 3.0 C / 180 s rule stays.
- **[ADR-299: Remote telemetry is opt-in and asked: off by default, a No in the dialog is final, a switch-off in Settings is asked again only after a new release](ADR-299-remote-telemetry-is-opt-in-and-asked-off-by-default-a-no-in-the-dialog-is-final-a-switch-off-in-settings-is-asked-again-only-after-a-new-release.md)** 🆕 *(Accepted 2026-11-26)*  
  The consent contract of remote telemetry (ADR-290's opt-in was left without a record when ADR-218 superseded it). The device computes `remote_telemetry.ask` from NVS `optin`/`offsrc`/`offrel`: ask when never set, or after a Settings switch-off once a new release runs; a No in the dialog is final; never on boards without PSRAM, where an on-write is ignored. Robert's decisions of 2026-11-26 (DMs 1575376983641301104, 1575376575451504731). TASK-3092.
  **Amended by ADR-309** (Proposed): the first telemetry beta shows the English consent text in every pack (ADR-302 d9, Robert's "A").
  **Amended by ADR-317**: a paused or blocked gateway backs off to at most 15 minutes, and the maintainer can stop and resume one gateway (Part B).
- **[ADR-304: One beta carries the ADR-298 guards, the new partition table and remote telemetry together (partly supersedes ADR-298 release order)](ADR-304-one-beta-carries-the-adr-298-guards-the-new-partition-table-and-remote-telemetry-together-partly-supersedes-adr-298-release-order.md)** *(Rejected 2026-11-27)*  
  Drafted after Robert's DMs of 2026-11-27 ("Dat MOET mee als je de remote telemetry in dev brengt", "Ik wil dat je meer tegelijk combineert en releaset"): drop the bridge release of ADR-298 and ship the guards, the table and remote telemetry in one beta. Migration stays USB only; a unit that updates through the browser runs the new firmware with old web files until it migrates. Rejected: Robert chose the bridge beta first (DM 1575993338816106708, "B"); ADR-298 stays as written.
- **[ADR-298: Grow the 4MB app slot to 2304K and shrink LittleFS to 704K, with a one-time USB migration (amends ADR-191)](ADR-298-grow-the-4mb-app-slot-to-2304k-and-shrink-littlefs-to-704k-with-a-one-time-usb-migration-amends-adr-191.md)** 🆕 *(Accepted 2026-11-26, amends ADR-191)*  
  Robert chose route A on 2026-11-26 (DM 1575388418098069604) to fit remote telemetry under the 98 % app gate: app0 0x100000 to 2304K, LittleFS 0x340000 at 704K, layout name `safeboot2`. One USB `--migrate` per existing 4MB unit; the USB tools detect the layout by app0 size and refuse `--update` on a mismatch; the file-system update refuses an image with a different block count. Accepted by Robert 2026-11-26 (interactive answers, relayed by the coordinator); the bench run of the migration is still to come.
  **Amended by ADR-316** (Proposed): table safeboot3, app0 2368K, LittleFS 640K; guards, marker and mirrors carry over.
  **Amended by ADR-309** (Proposed): flash_esp.py refuses a partial image set instead of detecting the layout.
- **[ADR-297: SAT's underheat exit counts only once the flame has burned 180 s; the at-max exit keeps only the 60 s start gate (amends ADR-236)](ADR-297-sat-s-underheat-exit-counts-only-once-the-flame-has-burned-180-s-the-at-max-exit-keeps-only-the-60-s-start-gate-amends-adr-236.md)** 🆕 *(Accepted, amends ADR-236)*  
  Guideline-level (ADR-080) with a host test gate (`tests/test_sat_overshoot_sustain.py`, TASK-3008). Sergeant D, entry 456: the 180 s underheat hold of ADR-236 only counts once the flame has burned 180 s since its current flame-on edge (earliest exit about 6 min after ignition); entry 463: the at-max exit keeps only the 60 s start gate (ADR-252). Replaces ADR-236's Must Not on a flame condition; the rest of ADR-236 stands.
  **Partly replaced by ADR-305** (Accepted 2026-11-28): the 180 s flame gate (points 1, 2, 4) is gone; the at-max exit has no start gate.
- **[ADR-296: SAT keeps one PWM ON clock per flame: a switch to continuous freezes it, a PWM re-entry resumes it, and the minimum burn counts from the real flame-on](ADR-296-sat-keeps-one-pwm-on-clock-per-flame-a-switch-to-continuous-freezes-it-a-pwm-re-entry-resumes-it-and-the-minimum-burn-counts-from-the-real-flame-on.md)** 🆕 *(Accepted)*  
  Guideline-level (ADR-080) with a host test gate (`tests/test_sat_pwm_on_freeze.py`, TASK-3039). Sergeant D, entries 475, 476, 478 and 479: leaving PWM with the flame burning keeps the ON time used; a re-entry in the same flame continues from it; continuous time does not count; the 180 s (600 s heat pump) minimum burn runs from the real flame-on; the clock resets when the flame goes out. Deliberate difference from thermo-nova, which resets on every PWM exit (pwm.py:106-108). Robert said yes to its four interpretations (ours) on 2026-11-25; it goes to Accepted only after F1-F10 is green on the real code and the bench confirms.
  **Replaced by ADR-305** (Accepted 2026-11-28): every PWM exit resets the ON time, as thermo-nova (`pwm.py:87-109`).
- **[ADR-249: SAT switches from continuous to PWM when the flow stays 1.5 C above the request for 30 s, with its own margin setting (supersedes the entry-22 rule)](ADR-249-sat-switches-from-continuous-to-pwm-when-the-flow-stays-1-5-c-above-the-request-for-30-s-with-its-own-margin-setting-supersedes-the-entry-22-rule.md)** (Superseded by ADR-305, 2026-12-11)
  Guideline-level (ADR-080) with a test gate (`tests/test_sat_overshoot_sustain.py`). Continuous to PWM when flow - requested >= `fPwmSwitchMargin` (new setting `satpwmswitchmargin`, default 1.5, 0.5-5.0) for 30 s (Sergeant D entries 327, 360); `fOvershootMargin` keeps 2.0 for the classifier. The 3.5 C / 30 s fail-safe stays (entry 359) and only acts when the switch margin is set above 3.5.
  **Partly superseded by ADR-254** (Accepted 2026-11-25): the code uses 2.0 C for 60 s (`SATtypes.h:566`, `fPwmSwitchMargin` 2.0), not 1.5 C for 30 s. The fail-safe is 3.0 C / 30 s since entry 429, not 3.5 C (`SATcycles.ino:41-42`; recorded in ADR-254).
  **Partly replaced by ADR-305** (Accepted 2026-11-28): the switch margin is a fixed 3.0 C for 60 s, the setting and the fail-safe are gone.
- **[ADR-409: The 5 minute count from PWM to continuous does not run in a SAT tolerance band pause (amends ADR-250)](ADR-409-the-5-minute-count-from-pwm-to-continuous-does-not-run-in-a-sat-tolerance-band-pause-amends-adr-250.md)** 🆕 *(Accepted 2026-12-25)*  
  Sergeant D, entry 705. While the band holds heating off, SAT does not go from PWM to continuous on this count; after the pause it starts again from zero (our reading). The firmware already does this.
- **[ADR-250: SAT tolerance band: at target + 0.1 C the CH bit goes off while PWM stays active, after a 180 s minimum burn; heating resumes below target - 0.1 C](ADR-250-sat-tolerance-band-at-target-0-1-c-the-ch-bit-goes-off-while-pwm-stays-active-after-a-180-s-minimum-burn-heating-resumes-below-target-0-1-c.md)** (Accepted; restart threshold and hold zone partly superseded by ADR-253)
  Guideline-level (ADR-080) with a test gate (`tests/test_sat_tolerance_band.py`). Amends ADR-199: a band stop (rooms at target + 0.1, fixed 0.1 C values of entry 326) clears only the CH bit; PWM, the setpoint and the PID keep running (entries 361, 384); a burn runs 180 s first (entries 275, 376); eco = main room decides, comfort = any usable room (entry 378).
  **Amended by ADR-343** (Accepted 2026-12-17): for a heat pump the minimum burn before a band stop is 600 s, not 180 s (entry 650); other sources keep 180 s. The code task TASK-3422 landed (569cf1a7c).
  **Amended by ADR-409** (Accepted 2026-12-25): in a band pause the 5 minute count from PWM to continuous does not run (entry 705).
- **[ADR-253: SAT tolerance band restarts below target + 0.1 after a 600 s minimum CH-off (partly supersedes ADR-250)](ADR-253-sat-tolerance-band-restarts-below-target-0-1-after-a-600-s-minimum-ch-off-partly-supersedes-adr-250.md)** (Accepted, partly supersedes ADR-250)
  Guideline-level (ADR-080) with a test gate (`tests/test_sat_tolerance_band.py`). Restart as soon as a room is below target + 0.1 (entry 401, replaces the target - 0.1 restart and the hold zone of ADR-250); after a band stop CH stays off 600 s counted from the CH-off (entries 402, 403); no room temperature never holds CH off.
  **Amended by ADR-343** (Accepted 2026-12-17): the 180 s minimum burn before the 600 s CH-off is 600 s for a heat pump (entry 650); the 600 s CH-off itself is unchanged.
- **[ADR-254: SAT switches from continuous to PWM when the flow stays 2 C above the request for 60 s, and a stored old default of 1.5 C migrates once (partly supersedes ADR-249)](ADR-254-sat-switches-from-continuous-to-pwm-when-the-flow-stays-2-c-above-the-request-for-60-s-and-a-stored-old-default-of-1-5-c-migrates-once-partly-supersedes-adr-249.md)** *(Superseded by ADR-305, 2026-12-11)*  
  Guideline-level (ADR-080) with test gates (`tests/test_sat_overshoot_sustain.py`, `tests/test_sat_pwm_margin_migration.py`). Sergeant D entry 407: continuous to PWM at flow - requested >= 2 C for 60 s (was 1.5 C / 30 s); Q-407a answered by Robert: 2.0 is the new default of `satpwmswitchmargin`, the 3.5 C / 30 s fail-safe stays; a stored 1.5 without the `SATpwmmargin2` marker becomes 2.0 once (TASK-2005).
  **Partly replaced by ADR-305** (Accepted 2026-11-28): fixed 3.0 C / 60 s, no 2.0 setting or migration, no fail-safe, no one-entry-per-flame lock.
- **[ADR-305: SAT mode switching, exits and the end-of-cycle verdict follow thermo-nova: start in continuous, PWM after 3.0 C over for 60 s, no fail-safe and no start gate](ADR-305-sat-mode-switching-exits-and-the-end-of-cycle-verdict-follow-thermo-nova-start-in-continuous-pwm-after-3-0-c-over-for-60-s-no-fail-safe-and-no-start-gate.md)** 🆕 *(Accepted 2026-11-28, Robert DM 1576143352036982909; replaces ADR-252 and ADR-296 in full, parts of ADR-249, ADR-254, ADR-236, ADR-297 and ADR-251)*  
  Guideline-level (ADR-080) with test gates (`tests/test_sat_overshoot_sustain.py`, `tests/test_sat_pwm_first_start.py`). Robert's option A with the cleanup in the same beta (entries 517 to 520): every heating start in continuous; PWM only at flow >= request + 3.0 C for 60 s or a continuous OVERSHOOT verdict at 3.0; exits underheat 3.0 C / 180 s, saturation 300 s, at-max, heater off; no start gate, fail-safe, per-flame lock, flame gate, kept ON time, hot-water clock pause or cold-cut delay; plain restore of the PWM flag after a restart; verdict margin fixed 3.0 (`satovershootmargin` only labels); `control_mode` ignored with a log line (thermo-nova 7beaaf5 `heating_control.py:197-378`, `pwm.py:87-115`, `:219-227`, `climate.py:544-545`).
  **Amended by ADR-306** (Accepted 2026-12-03): one overshoot margin, the setting `satpwmswitchmargin` (default 3.0, kept with its REST and MQTT fields), serves the switch, the verdict and the classification, and `satovershootmargin` goes; a stored 1.5 or 2.0 becomes 3.0 once (marker `SATpwmmargin3`).
  **Amended by ADR-323** (Accepted 2026-12-10): entry 593 (Q-PWMPAUSE1a = B): a full heating-off pauses PWM instead of ending it; heating resumes in PWM after the off time. Robert accepted this exception to the continuous start.
  **Amended by ADR-338** (Accepted 2026-12-11): entries 622 (Q-START1b = A) and 624 (Q-HANDBACK1 = A): an outside-temperature or flow hand-back from PWM pauses PWM as a heating-off does (ADR-323); SAT resumes in PWM after the off time instead of starting in continuous. Scope settled by entry 626 (both hand-backs), release 2.0.0 by entry 627; accepted after the answer to its OQ6 (Robert, DM 1580814774982156431; OQ6 answered A, entry 638). Since ADR-371 (Accepted 2026-12-22) the same exception covers the OpenTherm-loss hand-back.
  **Supersedes ADR-249 and ADR-254** (2026-12-11, Robert "B: koppelen + Superseded", interactive): their switch rules (1.5 C / 30 s, 2.0 C / 60 s, the fail-safe) are replaced by this ADR and ADR-306. One rule of theirs now lives only in the code: no catch-up. The SAT control timer skips missed ticks, so a sustained timer fires on the first control tick at least its length after the first qualifying tick (`SATcontrol.ino:8547-8550` at origin/dev 3973d0c24; Sergeant D entries 86, 95 and 109).
- **[ADR-307: SAT PWM and mode switching follow Alexwijn SAT 5.1.0 for the underheat flame gate, the ignition wait, the flame condition on enable, short-cycle verdicts and a 0.0 return; our rules stay elsewhere (amends ADR-305)](ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md)** *(Accepted 2026-12-06, amends ADR-305)*  
  Guideline-level (ADR-080). Robert (entry 542): align to 5.1.0, ours only where better. Adopted: the underheat flame gate (revives entry 456) with a 600 s ignition wait (180 s minimum burn and band wait kept), enable only with a burning flame, a PWM cycle under 180 s that looked too cold is uncertain, a 0.0 return counts as missing (entry 532). Kept: the boot wait of entry 263, the hourly-limit choices, leaving PWM on a demand stop (ADR-305), the plain restore, the live-flow duty (entry 541), and this tick's request as the overshoot reference (entry 497; the 300 s look-back was not adopted after a replay).
- **[ADR-306: SAT continuous-to-PWM margin is the user setting satpwmswitchmargin with default 3.0 (amends ADR-305)](ADR-306-sat-continuous-to-pwm-margin-is-the-user-setting-satpwmswitchmargin-with-default-3-0-amends-adr-305.md)** 🆕 *(Accepted 2026-12-03, amends ADR-305)*  
  Guideline-level (ADR-080) with test gates (`tests/test_sat_overshoot_sustain.py`, `tests/test_sat_cycle_classifier.py`, `tests/test_sat_pwm_margin_migration.py`). Robert (entry 522): the margin stays a setting, default 3.0. Robert (DM 1576146949323751437): one margin, one setting: the switch, the end-of-cycle verdict and the classification all use it, and `satovershootmargin` goes (acceptance waits for his confirmation). The coordinator: one-time migration of a stored 1.5 or 2.0 to 3.0. The underheat exit stays fixed at 3.0 C / 180 s.
- **[ADR-251: MsgID 3 plays no part in SAT PWM; the boiler's slave configuration no longer gates the continuous-to-PWM switch (amends ADR-249)](ADR-251-msgid-3-plays-no-part-in-sat-pwm-the-boiler-s-slave-configuration-no-longer-gates-the-continuous-to-pwm-switch-amends-adr-249.md)** 🆕 *(Proposed, amends ADR-249)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_sat_slave_lowload.py`, the loop scenario in `tests/test_sat_loop_integration.py`). Sergeant D entries 392 and 393 reverse entries 213-215: neither MsgID 3 HB bit 4 nor a missing MsgID 3 reply allows, refuses or ends PWM; the reply is only recorded and shown (TASK-2000).
  **Partly replaced by ADR-305** (Accepted 2026-11-28): the MsgID 3 veto code goes; the behaviour and the recorded reply stay.
- **[ADR-252: Every SAT heating start runs in PWM first and no PWM to continuous switch fires within 60 s after the flame lights](ADR-252-every-sat-heating-start-runs-in-pwm-first-and-no-pwm-to-continuous-switch-fires-within-60-s-after-the-flame-lights.md)** 🆕 *(Accepted)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_sat_pwm_first_start.py`). Sergeant D entries 385, 387, 389, 391 and 394: a heating start (heater OFF to ON, SAT enable without a flame, boot) enters PWM first once the flow is known, and the start phase ends 60 s after the first CH flame-on; hardware behaviour not yet verified (TASK-1942).
  **Replaced by ADR-305** (Accepted 2026-11-28): every heating start runs in continuous; no start gate; the restore after a restart is a plain restore.
- **[ADR-234: SAT heating curve self-tune: a 60 min hour counts when at least 90 % of its expected ticks are clean; excluded ticks stay out of the mean (amends ADR-205 decision 2)](ADR-234-sat-heating-curve-self-tune-a-60-min-hour-counts-when-at-least-90-of-its-expected-ticks-are-clean-excluded-ticks-stay-out-of-the-mean-amends-adr-205-decision-2.md)** 🆕 *(Accepted, amends ADR-205)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_sat_curve_selftune.py`). Sergeant D entries 340 and 369: an hour counts at 108 clean of the expected 120 ticks; excluded ticks stay out of the hour mean and the warm-up/floating counts (TASK-1932).
  **Amended by ADR-412** (Accepted 2026-12-26): the ticks in the settle time after a target change are not clean either (entry 707).
- **[ADR-412: The self-tune does not count the hours in which the room settles after a target change (amends ADR-234)](ADR-412-the-self-tune-does-not-count-the-hours-in-which-the-room-settles-after-a-target-change-amends-adr-234.md)** 🆕 *(Accepted 2026-12-26)*  
  Guideline-level (ADR-080). Robert and Sergeant D, entry 707. After a change of 0.5 C or more nothing counts until 2 hours have passed and the room is within 0.3 C of the target, at most 4 hours (TASK-3575).
- **[ADR-260: SAT heating curve self-tune decides every counted hour on a 12-hour window with a 0.05 step (supersedes the timing of ADR-205, ADR-228 and ADR-230)](ADR-260-sat-heating-curve-self-tune-decides-every-counted-hour-on-a-12-hour-window-with-a-0-05-step-supersedes-the-timing-of-adr-205-adr-228-and-adr-230.md)** 🆕
  Proposed (TASK-1889). Scope: Robert ("Die snellere self tune (1889) moet wel mee"); behaviour: Sergeant D entries 329 and 367, numbers Q-1889a option A by directive. A tuner "day" becomes a one-hour decision block: the window holds the last 12 counted hours, every counted hour decides, the step is 0.05; exclusions, phases and the 90 % hour stay. Window file version 3; REST/MQTT `window_hours` replace the day fields. Gate: `tests/test_sat_curve_selftune.py` (HourWindow).
- **[ADR-308: SAT heating curve self-tune counts a very-low-power hour when the room is more than 0.1 C below target (amends ADR-205)](ADR-308-sat-heating-curve-self-tune-counts-a-very-low-power-hour-when-the-room-is-more-than-0-1-c-below-target-amends-adr-205.md)** 🆕 *(Accepted 2026-12-04, amends ADR-205)*  
  Guideline-level (ADR-080), host test on the pure tuner block. Sergeant D entries 502 and 513 (Q-3106b B): a tick at minimum modulation counts when the error is above the 0.1 C warm-up band; every other exclusion, the 0.05 step and the 12-hour window stay. Robert (#dev-sat-mqtt 1576322428009975940) moves it from 2.1.0 into the next 2.0.0 beta. Replay: at 0.1 C the one affected capture (indigo_light, 25 h) shows no decision yet.
- **[ADR-310: SAT exposes a read-only 7-day curve advice: one weighted daily mean per local day, median over the last 7 days, in its own small file](ADR-310-sat-exposes-a-read-only-7-day-curve-advice-one-weighted-daily-mean-per-local-day-median-over-the-last-7-days-in-its-own-small-file.md)** 🆕 *(Superseded by ADR-352, 2026-12-18)*  
  Guideline-level (ADR-080), host tests on the pure tuner block. Entries 548 (Robert, Go) and 552 (Sergeant D: 7-day store fine, 12 counted hours unchanged): per counted hour an absolute implied coefficient, one 12 B slot per local day in /sat_advice7d.json, median over 7 days (at least 2), read-only REST curve_tune.advice_7d and flat MQTT topics; never a tuner input. Deviation from SAT 5.1.0: weighted mean within a day instead of a weighted median.
  **Amended by ADR-331** (Accepted 2026-12-10): adds the advice_reset command (MQTT and REST) that clears the ring and /sat_advice7d.json together.
  **Amended by ADR-340** (Proposed 2026-12-11): the 5.1.0 advisor as built (RAM, v2 file of closed days written on change, stack buffer instead of the ADR-090 guard, log names and cadence, reset keeps the settle).
- **[ADR-311: SAT underfloor cold setpoint is 22: a request of exactly 22 idles like 5.1.0 (amends ADR-199)](ADR-311-sat-underfloor-cold-setpoint-is-22-a-request-of-exactly-22-idles-like-5-1-0-amends-adr-199.md)** 🆕 *(Accepted 2026-12-04, amends ADR-199)*  
  Guideline-level (ADR-080), host test `tests/test_sat_cold_setpoint_underfloor.py`. Sergeant D entry 560 (Q-COLD21a = B): underfloor cold setpoint 22.0 instead of 21.0, rule at or below, radiators 28.2, hysteresis 0.5 kept as our interpretation. Amends ADR-199 decision on the underfloor value.
  **Amended by ADR-322** (Accepted 2026-12-07): entry 592 (Q-COLD21b = B): no hysteresis for underfloor, heating resumes above 22.0; radiators keep 0.5. Replaces decision 3 for underfloor (TASK-3253; flap simulation within its decision line; Robert, interactive 20:41).
- **[ADR-309: flash_esp.py refuses a partial image set instead of detecting the layout, and the telemetry consent text is English in every language pack for the first telemetry beta (amends ADR-298 and ADR-299)](ADR-309-flash-esp-py-refuses-a-partial-image-set-instead-of-detecting-the-layout-and-the-telemetry-consent-text-is-english-in-every-language-pack-for-the-first-telemetry-beta-amends-adr-298-and-adr-299.md)** 🆕 *(Proposed, amends ADR-298 and ADR-299)*  
  Guideline-level (ADR-080). Records what the flip release does: flash_esp.py writes a partition table only with both images (no layout detection); the consent dialog is English in all packs until Robert approves translations (ADR-302 d9; Robert DM 1576329710512775331 "A").
  **Amended by ADR-319**: the step is sized to the offset (0.05 to 0.20) and the window mean is balanced over four day-parts; the 12 hours and the empty window after a step stay.
  See ADR-320: its rule stays for the no-clock path; Sweep v4's 6-hour minimum and shift were measured and not taken.

- **[ADR-319: SAT heating curve self-tune balances the 12-hour window over four day-parts and sizes its step to the offset, at most 0.2 (amends ADR-260 and ADR-228)](ADR-319-sat-heating-curve-self-tune-balances-the-12-hour-window-over-four-day-parts-and-sizes-its-step-to-the-offset-at-most-0-2-amends-adr-260-and-adr-228.md)**
  Accepted 2026-12-03 by Robert (interactive, 23:06 and 23:26); guideline-level (ADR-080), gate: the host test of TASK-3237 and the replay of TASK-3236; scope 2.0.0, built before Sergeant D's answers (Robert, 23:04). Robert's sweep (29 Nov) and the 2026-12-03 model runs: per-part medians (night, morning, afternoon, evening), all well-filled parts and both phases agree, step clamp(0.8 x E / (shape/4), 0.05, 0.20), window still 12 counted hours and emptied after a step (entries 167, 423, 552); no clock gives today's rule. Q1-Q4 go to Sergeant D afterwards as 'built, do you want it changed'.
  **Amended by ADR-320**: stays for the 2.0.0 beta (Robert, DM 'B'); simulation uses the no-clock path; Sweep v4's 6-hour minimum and shift measured and not taken.

- **[ADR-320: SAT heating curve self-tune stays on ADR-319 (12 counted hours, emptied after a step, step at most 0.2): Sweep v4's 6-hour minimum and shift were measured and not taken](ADR-320-sat-heating-curve-self-tune-stays-on-adr-319-12-counted-hours-emptied-after-a-step-step-at-most-0-2-sweep-v4-s-6-hour-minimum-and-shift-were-measured-and-not-taken.md)** (Accepted, 2026-12-04)
  Robert's DM 'B' (1578289785905352789, entry 591): ADR-319 as accepted goes into the 2.0.0 beta (12 counted hours over at least 2 day-parts, midpoint, step 0.05-0.20, emptied after a step, ADR-228 veto); simulation uses the no-clock path. The TASK-3236 replay (sd 0.6, lags 22 h/66 h/two masses) measured Sweep v4 exactly (overshoot 0.36 at 66 h, 1.5 days) against ADR-319 (0.07-0.18, 4.3 days); every tuning rule still moves a right house in some runs. Guideline-level; check: host test DayPartTune (TASK-3237).

- **[ADR-321: One-click upgrade from GitHub: the browser fetches a release manifest and binaries from GitHub Pages, verifies SHA-256 and feeds the existing /update flow (amends ADR-262)](ADR-321-one-click-upgrade-from-github-the-browser-fetches-a-release-manifest-and-binaries-from-github-pages-verifies-sha256-and-feeds-the-existing-update-flow-amends-adr-262.md)** (Accepted, 2026-12-03)
  Robert's request (23:19, 23:21, 23:31): one-click from GitHub, beta channel setting, manual upload stays. Release assets cannot be read by a browser (no CORS header, measured); GitHub Pages can. Option A, chosen by Robert (DM 'A'): a per-release manifest with SHA-256 on Pages, the browser verifies and feeds the existing install flow; no firmware or endpoint change. Guideline-level (ADR-080).
  Pages is live (checked 2026-12-11 with curl): `channels.json` on the project Pages site answers HTTP 200 with beta 2.0.0-beta.584 and stable null. Earlier state: Robert, interactive 2026-12-04 07:34, "Pas na de bench van TASK-3243".
  **Amended by ADR-341** (Accepted 2026-12-11): item 4 gets one exception, a web-files-only repair of the running release when the web files do not match; item 8's download runs before the web-files write for that repair.
- **[ADR-322: SAT underfloor cold cutoff has no hysteresis: heating resumes above 22.0 like 5.1.0, radiators keep 0.5 (amends ADR-311)](ADR-322-sat-underfloor-cold-cutoff-has-no-hysteresis-heating-resumes-above-22-0-like-5-1-0-radiators-keep-0-5-amends-adr-311.md)** 🆕 *(Accepted 2026-12-07, amends ADR-311)*  
  Guideline-level (ADR-080), host tests of TASK-3253. Sergeant D entry 592 (Q-COLD21b = B): underfloor cold cutoff without hysteresis, resume above 22.0 like 5.1.0; radiators keep 0.5 (entry 199); entry 98 stays. One per-system helper next to satGetColdSetpoint. Scope 2.0.0 (Robert, interactive 14:1x, 2026-12-04) with the flap simulation as gate; acceptance after that result and Robert's yes.
- **[ADR-323: SAT keeps PWM paused through a full heating-off and resumes it after its off time, like 5.1.0 (amends ADR-305)](ADR-323-sat-keeps-pwm-paused-through-a-full-heating-off-and-resumes-it-after-its-off-time-like-5-1-0-amends-adr-305.md)** (Accepted, 2026-12-10, amends ADR-305)  
  Guideline-level (ADR-080). Sergeant D entry 593 (Q-PWMPAUSE1a = B), revisits the heating-off part of entry 462: cold cutoff, valves closed and summer simmer pause PWM like 5.1.0 pwm.suspend(); resume through the normal schedule (off time, per-hour limit). Answers ADR-307 item (b); the restart part (Q-PWMBOOT1a) stays open. Needs Robert's yes and scope.
  **Amended by ADR-347** (Accepted 2026-12-12): entries 641 (Q-FAULTMM1 = A) and 642 (Q-FAULTPWM1 = A): a boiler fault is a fourth full heating-off; the fault stop pauses PWM with the same helper and sends the configured maximum modulation. Accepted by Robert 2026-12-12 (interactive).
- **[ADR-324: SAT removes the Thermal comfort model and its humidity input: setting, REST keys and MQTT topics are retired](ADR-324-sat-removes-the-thermal-comfort-model-and-its-humidity-input-setting-rest-keys-and-mqtt-topics-are-retired.md)** *(Accepted 2026-12-06)*  
  Guideline-level (ADR-080), host test of TASK-3180. Sergeant D entries 597 and 598 (option A), Robert's scope entry 600: SAT regulates on the measured room temperature; the settings SATthermalcomfort and SAThumiditytimeout, the humidity input (MQTT sat/humidity, REST POST /api/v2/sat/humidity), their REST keys and the topics sat/thermal_comfort, sat/humidity_timeout_s, sat/humidity, sat/humidity_valid, sat/summer_simmer_index and sat/summer_simmer_perception are removed; the summer cutoff and sat/ble_humidity stay.

- **[ADR-294: Frost guard: with SAT off and no thermostat on the bus the gateway sends CS=30 with CH=1 while the measured room is at or below 6 C, until 7 C](ADR-294-frost-guard-with-sat-off-and-no-thermostat-on-the-bus-the-gateway-sends-cs-30-with-ch-1-while-the-measured-room-is-at-or-below-6-c-until-7-c.md)** 🆕 *(Accepted 2026-11-26)*
  **Amended by ADR-379** (Accepted 2026-12-23): a connected thermostat blocks the guard only while it asks for heat, its MsgID 24 counts as a room source, and a user CS= below 8 no longer blocks the guard.
  **Amended by ADR-381** (Accepted 2026-12-23): SAT in control no longer keeps the guard off.
- **[ADR-293: SAT regulates on one primary room temperature source with a fixed fallback order, and BLE feeds SAT only from the pinned sensor](ADR-293-sat-regulates-on-one-primary-room-temperature-source-with-a-fixed-fallback-order-and-ble-feeds-sat-only-from-the-pinned-sensor.md)** 🆕 *(Accepted)*  
  SATroomsource (default auto: pinned BLE > areas > external > thermostat) puts one source first; a stale primary falls back along the auto order, then heating curve only. BLE drives SAT only from the pinned MAC; failover only to area sensors, off by default; one-time migration keeps stored pins with a confirm notice. sat/room_source, sat/room_temp_source (TASK-3011, TASK-3015).

- **[ADR-295: Emergency heap recovery drops the /ws clients by aborting their TCP connections instead of a WebSocket close (partly supersedes ADR-107 action 1)](ADR-295-emergency-heap-recovery-drops-the-ws-clients-by-aborting-their-tcp-connections-instead-of-a-websocket-close-partly-supersedes-adr-107-action-1.md)** 🆕 *(Accepted 2026-11-27, partly supersedes ADR-107 action 1)*  
  TASK-3025: at CRITICAL heap the recovery aborts each tracked /ws pcb (local port 80, remote IP/port of a tracked client) under LOCK_TCPIP_CORE() instead of otLogWs.closeAll(), whose close frame may never leave; no library change, no cross-task client pointer. ADR-107 actions 2 and 3 stand.

- **[ADR-261: The WiFi dead-link streak continues across a re-association while the heap is starved (amends ADR-258)](ADR-261-the-wifi-dead-link-streak-continues-across-a-re-association-while-the-heap-is-starved-amends-adr-258.md)** 🆕 *(Accepted)*  
  Guideline-level (ADR-080) with a test gate (`tests/test_wifi_deadlink.py`, scenario `starved_flap`). Amends ADR-258: while the largest free block is under 4 KB, a WiFi re-association no longer resets the dead-probe streak, so a starved unit whose AP keeps re-associating (TASK-2026 run 3 on .63: 7 outages in 30 min) still reaches the forced reconnect and the restart. Open: Robert's choice between A, C (this ADR) and B.
  **Amended by ADR-330** (Accepted 2026-12-12): under a starved heap a REST request without a completed response counts as a dead tick even when the gateway answers ping; a quiet unit keeps the ICMP rule.

- **[ADR-196: SAT behaviour ground truth: Sergeant D's recorded decisions, then pinned thermo-nova, then specs, then firmware](ADR-196-sat-behaviour-ground-truth-sergeant-d-s-recorded-decisions-then-pinned-thermo-nova-then-specs-then-firmware.md)** *(Superseded by ADR-292)*  
  Source order for every SAT statement or change: `docs/sat/decisions/sergeant-d-corrections.md` entries, then thermo-nova at 7beaaf5 (`file:line`), then `thermo-nova-spec.md`, then the firmware and its docs, which are never the authority. Read the corrections file first, cite the entry or say none covers it, put conflicts to Sergeant D. Guideline-level, no CI gate.
- **[ADR-292: SAT ground truth: our implementation and the recorded decisions are leading, Alex Wijn's SAT is a reference (supersedes ADR-196)](ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md)** 🆕 *(Accepted, supersedes ADR-196)*  
  Maintainer directive 2026-11-21 ("De implementatie die wij hebben van SAT is leidend"). New order: recorded decisions of Sergeant D and Robert, then our implementation (code vs decision: the decision wins), then the OpenTherm spec, application notes and field data, then Alex Wijn's SAT as reference (`other-projects/SAT-develop/` at ba515c8, `thermo-nova-spec.md` from 7beaaf5). Sergeant D stays the designer; his references to Alex's code get a factual comparison with pros, cons and a recommendation. Guideline-level, text drift guard `tests/test_sat_ground_truth_block.py`. Open: the parity tests that read the removed thermo-nova folder now skip (Robert).

  **Reference refreshed** (2026-11-28, entries 536 and 537, origin/dev 002b88b75): the reference `other-projects/SAT-develop/` now tracks Alex Wijn's latest 5.x release (5.1.0 = `9c2fad9`), not `develop`; the ranking is unchanged.

  **Amended by ADR-329** (Accepted 2026-12-07): decision item 4 names the latest Alexwijn SAT 5.x release (snapshot `other-projects/SAT-develop/`, `UPSTREAM_COMMIT`) as the reference; develop ba515c8, the 7beaaf5 pin and `thermo-nova-spec.md` become historical.
- **[ADR-248: The Home Assistant climate entity follows SAT while SAT is enabled, with a fixed discovery and routing in the firmware](ADR-248-the-home-assistant-climate-entity-follows-sat-while-sat-is-enabled-with-a-fixed-discovery-and-routing-in-the-firmware.md)** 🆕 *(Accepted)*  
  Contract decision, verified by the TASK-1979 host tests (discovery compose and command handler). The existing climate.Thermostat keeps its uniq_id; its target command goes to `set/<node>/sat/climate_target`, which sets SAT's target while SAT is enabled (ADR-179) and sends `TT=` otherwise; `sat/climate_target` and `sat/climate_current` carry SAT's values while enabled and TrSet/Tr while off; presets use the existing `sat/preset` topics; `min_temp` 5. Decided by Robert after Sergeant D's proposal (corrections entries 351-353). Open: Q-1979a (the `OTGW_Thermostat` naming).
- **[ADR-435: SAT gets its own thermostat card in Home Assistant next to the existing one (amends ADR-248)](ADR-435-sat-gets-its-own-thermostat-card-in-home-assistant-next-to-the-existing-one-amends-adr-248.md)** 🆕 *(Accepted 2026-12-30)*  
  Guideline-level (ADR-080). Proposed for TASK-3968. The new card shows and sets SAT only, on `sat/target`, `sat/room_temp`, `sat/enabled` and the new `sat/hvac_action`; the existing card stays as it is and shows Off without a thermostat (ADR-156).
- **[ADR-439: SAT stops when an outside controller no longer confirms it, if the user asks for that](ADR-439-sat-stops-when-an-outside-controller-no-longer-confirms-it-if-the-user-asks-for-that.md)** 🆕 *(Accepted)*  
  Guideline-level (ADR-080). TASK-3986 (GH #757), accepted by Robert on 2026-12-31; to be built after 2.0.3. Off by default. An outside controller confirms SAT now and then; without a fresh confirmation SAT is switched off, the thermostat takes over, the reason is shown, and SAT stays off until somebody switches it on.
- **[ADR-255: The HA simulation switch has a second availability topic and is unavailable while a boiler answers (partly supersedes ADR-102)](ADR-255-the-ha-simulation-switch-has-a-second-availability-topic-and-is-unavailable-while-a-boiler-answers-partly-supersedes-adr-102.md)** 🆕 *(Accepted, partly supersedes ADR-102)*  
  User Decision (Robert, option "A", TASK-2014). Guideline-level (ADR-080), verified by the planned TASK-2014 host test. Only the SAT simulation switch gets `avty` = device LWT plus retained `sat/simulation_available` with `avty_mode` all, so HA shows it unavailable while enabling simulation is refused (a boiler answers, TASK-795); every other entity keeps ADR-102's single LWT availability. Same mechanism as the Rejected ADR-142, which was closed for never being built, not on a technical objection.

- **[ADR-303: BLE child-device entities in Home Assistant expire when their values stop, after 1260 s (partly supersedes ADR-102 for BLE sensors only)](ADR-303-ble-child-device-entities-in-home-assistant-expire-when-their-values-stop-after-1260-s-partly-supersedes-adr-102-for-ble-sensors-only.md)** 🆕 *(Proposed 2026-11-27)*  
  Records the `exp_aft` 1260 s that c24417857 (TASK-2971.1, beta.434) put on the BLE entities: 660 s heartbeat + 2 x 300 s scan interval, the longest gap while a probe is alive. A dead probe turns unavailable in HA within about 21 min. Every other entity keeps ADR-102 (availability reflects only the MQTT link).

### ADR Governance

- **[ADR-080: Binding ADR Rules Must Have a CI Gate](ADR-080-binding-adr-rules-must-have-a-ci-gate.md)** 🆕  
  Pattern-level ADRs that claim to be binding must either ship with a CI verification gate or be explicitly labelled guideline-level. Sets the bar for what "binding" means in this corpus and the basis for the guideline-vs-binding distinction used by ADR-088, ADR-089, and ADR-090.

## ADR Template

`docs/adr/README.md` is the canonical ADR guide for this repository. Other instruction files should link here instead of restating ADR templates or lifecycle rules.

When creating new ADRs, use this structure:

```markdown
# ADR-XXX: [Title]

**Status:** Proposed | Accepted | Deprecated | Superseded by ADR-XXX  
**Date:** YYYY-MM-DD

## Context
Explain the situation or problem that prompted this decision.

## Decision
State the choice that was made.

## Alternatives Considered
List alternatives with pros/cons and why they weren't chosen.

## Consequences
What results from this decision?
- **Positive:** Benefits
- **Negative:** Drawbacks
- **Risks & Mitigation:** Potential issues and how they're addressed

## Related Decisions
Reference other ADRs that relate to this decision.

## References
Links to relevant documentation, code, or resources.
```

## Key Architectural Themes

### Memory Constraints

The ESP8266's limited RAM (~40KB usable) drives many architectural decisions:

- Static buffer allocation (ADR-004, ADR-053)
- PROGMEM for strings (ADR-009)
- No HTTPS/TLS (ADR-003)
- Client connection limits
- Heap monitoring and adaptive throttling (ADR-030, ADR-089)
- Re-entrancy guards on shared scratch state (ADR-090)

### Local Network Only

The firmware is designed for trusted local network deployment:

- HTTP only, no HTTPS (ADR-003)
- **No authentication by default** on management endpoints (Web UI, REST API, filesystem, firmware upload)
- WebSocket uses ws:// not wss://
- **Security via network isolation** (primary security control)

**Security Recommendations:**

- Deploy only on trusted, isolated local networks
- Use VPN for remote access (never expose directly to internet)
- Consider adding authentication layer for production deployments
- Implement network segmentation to limit device access
- Regularly review network access controls

### Home Assistant Focus

Primary integration target is Home Assistant:

- MQTT Auto-Discovery (ADR-006, ADR-077)
- Standard HA entity patterns
- Climate control integration
- Zero-configuration setup
- Retained-discovery self-heal (ADR-062)

### Cooperative Multitasking

Single-core ESP8266 requires careful task management:

- Timer-based scheduling (ADR-007)
- Non-blocking operations (ADR-047, ADR-048, ADR-058)
- Watchdog feeding
- No delay() calls
- Time-boundary single-caller contract (ADR-086)

### Arduino Ecosystem

Maintaining Arduino compatibility for community contributions:

- Arduino framework (ADR-001, ADR-013)
- Modular .ino files (ADR-002)
- Arduino IDE support
- Standard Arduino libraries where possible
- PlatformIO as primary build for dual-target firmware (ADR-083)

### Dual-Platform Reach

The 2.0.0 line supports both ESP8266 and ESP32:

- Unified platform abstraction (ADR-061)
- OTGW32 hardware variant (ADR-063)
- OT-Direct (PIC-less) mode on ESP32 (ADR-064, ADR-068, ADR-087)
- Generic OT-bus state topics (ADR-084)
- LTS Core 2.7.4 pin on the ESP8266 line for stability (ADR-082)

## Architectural Dependencies

**Foundation Layer** (all other ADRs depend on these):

```text
ADR-001 (ESP8266) ──┬──> Establishes: 40KB RAM, no HTTPS, single-core
                     │
                     ├──> ADR-004 (Static Buffers) ──> Referenced by 8+ ADRs
                     ├──> ADR-007 (Timers) ──────────> Referenced by 6+ ADRs
                     └──> ADR-013 (Arduino) ─────────> Foundation for all
```

**Most Referenced ADRs** *(advisory; counts are estimates from earlier audits and are not re-counted on every commit)*:

- **ADR-004:** Static Buffer Allocation (~8 references)
- **ADR-001:** ESP8266 Platform (~7 references)
- **ADR-007:** Timer-Based Scheduling (~6 references)
- **ADR-008:** LittleFS Persistence (~5 references)
- **ADR-051:** Dual Encapsulating Structs (referenced by ADR-079, ADR-081, etc.)
- **ADR-080:** Binding ADR rules CI gate (referenced by ADR-088, ADR-089, ADR-090)

**Decision Timeline** (earliest to latest):

1. 2016: ADR-001 (ESP8266), ADR-013 (Arduino)
2. 2018: ADR-002 (Modular), ADR-003 (HTTP-only), ADR-007 (Timers)
3. 2019: ADR-005 (WebSocket), ADR-012 (PIC upgrade), ADR-020 (Sensors)
4. 2020: ADR-004 (Static buffers), ADR-008 (LittleFS migration)
5. 2021: ADR-015 (NTP + AceTime)
6. 2024: ADR-019 (API v2)
7. 2026 Q1: ADR-025 (Safari WebSocket fix), ADR-026 (Cache-busting), ADR-027 (Version warnings), ADR-036 (Boot sequence), ADR-037 (Gateway mode), ADR-038 (Data flow), ADR-039 (OTGraph)
8. 2026 Q1: ADR-040 (MQTT source topics), ADR-041 (JIT HA discovery), ADR-042 (No ArduinoJson), ADR-043 (Triple-reset WiFi), ADR-044 (Global state header definition), ADR-045 (PS=1 summary parsing)
9. 2026 Q1: ADR-054 (Optional HTTP Basic Auth), ADR-055 (Webhook HTTP integration), ADR-056 (Protected admin contract), ADR-057 (Webhook delivery + test endpoint policy)
10. 2026 Q1-Q2: ADR-058 (Non-blocking PIC PR=), ADR-059 (Ser2net queue awareness), ADR-060 (PIC availability guard pattern)
11. 2026 Q2: ADR-061 (Platform abstraction), ADR-062 (Retained discovery verification), ADR-063 (OTGW32 hardware), ADR-064 (OT-Direct mode), ADR-065 (otgw-pic subtree), ADR-066 (Thermostat auto-detect), ADR-067 (SSD1306 OLED), ADR-068 (OT-Direct schedule tuning)
12. 2026 Q2: ADR-069 to ADR-073 (SAT PID, memory, heating curve, platform compat, MQTT topics), ADR-074 (ADR audit SAT phase), ADR-075 (WiFi reconnect timeout tuning), ADR-076 (SAT OPV calibration)
13. 2026 Q2: ADR-077 (Streaming HA discovery), ADR-078 (MQTT sub-command dispatch), ADR-079 (Per-component type headers), ADR-080 (Binding ADR rules CI gate), ADR-081 (Types merge into stuff)
14. 2026 Q2: ADR-082 (Core 2.7.4 LTS pin), ADR-083 (PlatformIO primary), ADR-084 (Generic OT-bus topics), ADR-085 (SAT integration, renumbered), ADR-086 (Time-boundary single caller, renumbered), ADR-087 (Frame Bridge, renumbered)
15. 2026 Q2: ADR-088 (MQTT status burst windowing), ADR-089 (Heap tier machine contract), ADR-090 (Re-entrancy guard pattern)
16. 2026 Q2: ADR-093 (HA discovery retained-config orphan cleanup), ADR-097 (MQTT publish gating by source and slave-echo, renumbered from ADR-066)

## When to Create an ADR

Create an ADR when making a decision that:

- Changes architecture, service/module boundaries, deployment topology, or integration patterns
- Changes non-functional requirements such as security, availability, performance, privacy/compliance, or resilience
- Changes external interfaces or contracts, including API behavior and breaking changes
- Introduces or replaces frameworks, libraries, tooling, or build/CI patterns with broad architectural impact
- Has long-term impact on the architecture
- Affects multiple components or modules
- Involves trade-offs between alternatives
- Constrains future development choices
- Addresses a significant technical challenge
- Changes existing architectural patterns

## When NOT to Create an ADR

Don't create ADRs for:

- Bug fixes that don't change architecture
- Code refactoring that maintains same structure
- Configuration changes
- Documentation updates
- Small dependency or tooling updates without architectural impact
- Minor feature additions within existing patterns

## ADR Workflow

- **Before implementing:** Read the relevant ADRs to align with existing decisions.
- **During planning:** Create or update an ADR when a change materially alters architecture, protocols, data flow, or external behavior.
- **After implementation:** Update the ADR status as needed and link the ADR from the PR or review description.
- **Binding vs. guideline:** Per ADR-080, pattern-level rules that claim to be binding must ship with a CI gate. ADRs without a CI gate are guideline-level and should be labelled as such.

## Implementation Notes

**Heap Tier Thresholds on `dev` (ADR-030's ladder, restored by ADR-167):**

- `HEAP_CRITICAL` — less than 3072 bytes (emergency recovery; the only tier that still gates anything)
- `HEAP_WARNING` — 3072 to 5120 bytes (observability only)
- `HEAP_LOW` — 5120 to 8192 bytes (observability only)
- `HEAP_HEALTHY` — greater than 8192 bytes
- No fragmentation-aware promotion: ADR-089's `HEAP_FRAG_PROMOTE_MAXBLOCK` was removed by ADR-167

On `otgw-1.x.x` (ESP8266) ADR-089's re-baselined ladder is still in force:
1536 / 3072 / 5120 with `HEAP_FRAG_PROMOTE_MAXBLOCK` = 1536.

**Verifying memory measurements:**

```bash
# Build and check binary size
python build.py --firmware
size build/OTGW-firmware.elf

# Monitor heap at runtime via telnet (port 23)
> s  # Show status including free heap
```

**Version Numbering:**

- Release versions: `v1.0.0`, `v1.0.1`, `v2.0.0`
- Release candidates: `v1.0.0-rc1`, `v1.0.0-rc4`
- Development builds: `v1.0.0-dev+gitSHA`

Refer to specific RC numbers when documenting pre-release features.

## Superseding ADRs

When an architectural decision changes:

1. Accepted ADRs are immutable; do NOT modify the original ADR beyond the status line needed to record supersession
2. Create a new ADR that supersedes the old one
3. Update the old ADR's status to "Superseded by ADR-XXX"
4. Reference the original ADR in the new one

## ADR Skill

ADR maintenance in this repository is driven by the **adr-kit** plugin (skill: `/adr-kit:adr`, subagent: `adr-generator`). The plugin lives in the Claude Code plugin cache (`~/.claude/plugins/cache/rvdbreemen-adr-kit/`) and is configured per project via `.adr-kit.json` in the repo root. The GitHub Copilot ADR skill in `.github/skills/adr/` stays for Copilot users (Robert, D4, 2026-11-20); for Claude Code the adr-kit plugin is the authority and this section describes it.

The ADR skill helps you:

- Create well-structured ADRs using the canonical sections (Context, Decision, Alternatives, Consequences, Related)
- Lint the ADR corpus for canonical structure (`bin/adr-lint` from the plugin)
- Check code changes against existing ADRs before merging
- Distinguish binding (CI-gated) ADRs from guideline-level ADRs per ADR-080
- Maintain this README as the navigation hub when ADRs are added, superseded, or renumbered

**To use the skill from Claude Code:**

```text
/adr-kit:adr               # interactive ADR workflow (create / supersede / lint)
```

Or invoke the subagent directly for a concrete creation task:

```text
Use the adr-generator agent to draft ADR-NNN for <decision>
```

See `.adr-kit.json` for project-specific configuration (lint scope, naming policy, ignore lists). The plugin's documentation at `~/.claude/plugins/cache/rvdbreemen-adr-kit/README.md` covers slash commands, workflow, and CLI usage.

## Resources

- **adr-kit plugin** (`/adr-kit:adr` skill, `adr-generator` subagent): the active ADR workflow tooling for this repo, configured via `.adr-kit.json`.
- **adr-lint CLI**: `bin/adr-lint` from the plugin cache, run by the `/adr-kit:adr` lint flow.
- **ADR Best Practices:** <https://adr.github.io/>
- **Michael Nygard's ADR Template:** <https://github.com/joelparkerhenderson/architecture-decision-record>
- **Evaluation Framework:** `evaluate.py` (enforces decisions like PROGMEM usage)

## Maintenance

ADRs are living documentation:

- Review ADRs when onboarding new developers
- Reference ADRs in code reviews
- Update ADR status when decisions change
- Link from code comments to relevant ADRs
- Use ADRs to inform agent and copilot instructions
- Keep this README in sync with the ADR corpus (TASK-427 closed the gap from ADR-058 through ADR-088 on 2026-04-26; future additions should land here at the time the ADR is accepted)

---

*For questions about these ADRs or to propose new ones, please open an issue on GitHub.*

<!-- adr-kit-index:begin -->
## ADR Index

Generated by `bin/adr-index`. Do not edit between the sentinels.

### Summary

| Metric | Count |
| --- | ---: |
| Total ADRs | 413 |
| Accepted | 346 |
| Amended | 2 |
| Deprecated | 2 |
| Proposed | 4 |
| Rejected | 6 |
| Superseded | 53 |
| Duplicate IDs | 0 |

### Decisions

| ADR | Title | Status | Date | Supersession | File |
| --- | --- | --- | --- | --- | --- |
| ADR-001 | ESP8266 Platform Selection | Superseded | - | Superseded by ADR-061 | ADR-001-esp8266-platform-selection.md |
| ADR-002 | Modular .ino File Architecture | Accepted | - | - | ADR-002-modular-ino-architecture.md |
| ADR-003 | HTTP-Only Network Architecture (No HTTPS) | Accepted | - | - | ADR-003-http-only-no-https.md |
| ADR-004 | Static Buffer Allocation Strategy | Superseded | - | Superseded by ADR-053 | ADR-004-static-buffer-allocation.md |
| ADR-005 | WebSocket for Real-Time Streaming | Superseded | - | Superseded by ADR-133 | ADR-005-websocket-real-time-streaming.md |
| ADR-006 | MQTT Integration Pattern | Accepted | - | - | ADR-006-mqtt-integration-pattern.md |
| ADR-007 | Timer-Based Task Scheduling | Accepted | - | - | ADR-007-timer-based-task-scheduling.md |
| ADR-008 | LittleFS for Configuration Persistence | Accepted | - | - | ADR-008-littlefs-configuration-persistence.md |
| ADR-009 | PROGMEM Usage for String Literals | Accepted | - | - | ADR-009-progmem-string-literals.md |
| ADR-010 | Multiple Concurrent Network Services | Accepted | - | - | ADR-010-multiple-concurrent-network-services.md |
| ADR-011 | External Hardware Watchdog for Reliability | Amended | - | - | ADR-011-external-hardware-watchdog.md |
| ADR-012 | PIC Firmware Upgrade via Web UI | Accepted | - | - | ADR-012-pic-firmware-upgrade-via-web.md |
| ADR-013 | Arduino Framework Over ESP-IDF | Accepted | - | - | ADR-013-arduino-framework-over-esp-idf.md |
| ADR-014 | Dual Build System (Makefile + Python Script) | Superseded | - | Superseded by ADR-083 | ADR-014-dual-build-system.md |
| ADR-015 | NTP and AceTime for Time Management | Accepted | - | - | ADR-015-ntp-acetime-time-management.md |
| ADR-016 | OpenTherm Command Queue with Deduplication | Accepted | - | - | ADR-016-opentherm-command-queue.md |
| ADR-017 | WiFiManager for Initial Configuration | Accepted | - | - | ADR-017-wifimanager-initial-configuration.md |
| ADR-018 | ArduinoJson for Data Interchange | Superseded | - | Superseded by ADR-042 | ADR-018-arduinojson-data-interchange.md |
| ADR-019 | REST API Versioning Strategy | Accepted | - | - | ADR-019-rest-api-versioning-strategy.md |
| ADR-020 | Dallas DS18B20 Temperature Sensor Integration | Accepted | - | - | ADR-020-dallas-ds18b20-sensor-integration.md |
| ADR-021 | S0 Pulse Counter Hardware Interrupt Architecture | Accepted | - | - | ADR-021-s0-pulse-counter-interrupt-architecture.md |
| ADR-022 | GPIO Output Control (Bit-Flag Triggered Relays) | Superseded | 2026-10-24 | Superseded by ADR-200 | ADR-022-gpio-output-bit-flag-control.md |
| ADR-023 | File System Explorer HTTP Architecture | Accepted | - | - | ADR-023-filesystem-explorer-http-api.md |
| ADR-024 | Debug Telnet Command Console | Accepted | - | - | ADR-024-debug-telnet-command-console.md |
| ADR-025 | Safari WebSocket Connection Management During Firmware Upload | Accepted | - | - | ADR-025-safari-websocket-connection-management.md |
| ADR-026 | Conditional JavaScript Cache-Busting for Firmware/Filesystem Version Mismatches | Superseded | - | Superseded by ADR-139 | ADR-026-conditional-javascript-cache-busting.md |
| ADR-027 | Version Mismatch Warning System in Web UI | Accepted | - | - | ADR-027-version-mismatch-warning-system.md |
| ADR-028 | File Streaming Over Loading for Memory Safety | Accepted | - | - | ADR-028-file-streaming-over-loading.md |
| ADR-029 | Simple XHR-Based OTA Flash (KISS Principle) | Accepted | - | - | ADR-029-simple-xhr-ota-flash.md |
| ADR-030 | Heap Memory Monitoring and Emergency Recovery | Accepted | - | - | ADR-030-heap-memory-monitoring-emergency-recovery.md |
| ADR-031 | Two-Microcontroller Coordination Architecture | Accepted | - | - | ADR-031-two-microcontroller-coordination-architecture.md |
| ADR-032 | No Authentication Pattern (Local Network Security Model) | Accepted | - | - | ADR-032-no-authentication-local-network-security.md |
| ADR-033 | Dallas Sensor Custom Labels and Graph Visualization | Accepted | - | - | ADR-033-dallas-sensor-custom-labels-graph-visualization.md |
| ADR-034 | Non-Blocking Modal Dialogs for User Input | Accepted | - | - | ADR-034-non-blocking-modal-dialogs.md |
| ADR-035 | RESTful API Compliance Strategy | Accepted | - | - | ADR-035-restful-api-compliance-strategy.md |
| ADR-036 | Boot Sequence Initialization Ordering | Accepted | - | - | ADR-036-boot-sequence-ordering.md |
| ADR-037 | Gateway Mode Detection via PR=M Polling | Accepted | - | - | ADR-037-gateway-mode-detection.md |
| ADR-038 | OpenTherm Message Data Flow Pipeline | Accepted | - | - | ADR-038-opentherm-data-flow-pipeline.md |
| ADR-039 | Real-Time OTGraph Charting Architecture | Accepted | - | - | ADR-039-otgraph-real-time-charting.md |
| ADR-040 | MQTT Source-Specific Topics for OpenTherm Values | Accepted | - | - | ADR-040-mqtt-source-specific-topics.md |
| ADR-041 | Just-In-Time Home Assistant MQTT Discovery | Accepted | - | - | ADR-041-jit-ha-discovery.md |
| ADR-042 | Streaming JSON I/O — No ArduinoJson | Superseded | - | Superseded by ADR-141; Supersedes ADR-018 | ADR-042-streaming-json-no-arduinojson.md |
| ADR-043 | Reset-Pattern WiFi Recovery Trigger | Superseded | 2026-11-14 | Superseded by ADR-238 | ADR-043-reset-pattern-wifi-recovery.md |
| ADR-044 | Global State — extern Declaration in Header, Definition in .ino | Accepted | - | - | ADR-044-global-state-header-definition-pattern.md |
| ADR-045 | PS=1 Print Summary Parsing | Superseded | - | Superseded by ADR-046 | ADR-045-ps1-print-summary-parsing.md |
| ADR-046 | PS=1 Summary Translation with Shared Publish Helpers | Accepted | - | Supersedes ADR-045 | ADR-046-ps1-summary-translation-shared-publish-helpers.md |
| ADR-047 | Non-Blocking WiFi Reconnect State Machine | Superseded | - | Superseded by ADR-075 | ADR-047-nonblocking-wifi-reconnect.md |
| ADR-048 | Non-Blocking Webhook State Machine with Retry | Superseded | - | Superseded by ADR-136 | ADR-048-nonblocking-webhook-state-machine.md |
| ADR-049 | String Class Prohibition in Protocol Paths | Accepted | - | - | ADR-049-string-prohibition-protocol-paths.md |
| ADR-050 | Centralized API Route Dispatch Table | Accepted | - | - | ADR-050-centralized-api-route-dispatch.md |
| ADR-051 | Dual Encapsulating Structs (Settings + State) | Accepted | - | - | ADR-051-dual-encapsulating-structs.md |
| ADR-052 | MQTT Publish Eligibility and Reconnect Refresh Contract | Accepted | - | - | ADR-052-mqtt-publish-eligibility-contract.md |
| ADR-053 | Large Feature Buffer Static Allocation | Accepted | - | Supersedes ADR-004 | ADR-053-large-feature-buffer-static-allocation.md |
| ADR-054 | Optional HTTP Basic Authentication for Settings | Superseded | - | Superseded by ADR-056 | ADR-054-optional-http-basic-auth.md |
| ADR-055 | Webhook Outbound HTTP Integration | Superseded | - | Superseded by ADR-057 | ADR-055-webhook-outbound-http-integration.md |
| ADR-056 | Protected Admin Endpoint Security and Secret-Handling Contract | Accepted | - | Supersedes ADR-054 | ADR-056-protected-admin-endpoint-security-and-secret-handling-contract.md |
| ADR-057 | Webhook Delivery, Retry, and Protected Test Endpoint Policy | Accepted | - | Supersedes ADR-055 | ADR-057-webhook-delivery-retry-and-protected-test-endpoint-policy.md |
| ADR-058 | Non-blocking PIC Command/Response for PR= Queries | Accepted | - | - | ADR-058-nonblocking-pic-command-response.md |
| ADR-059 | Ser2net Queue Awareness and Serial Bus Coordination | Accepted | - | - | ADR-059-ser2net-queue-awareness.md |
| ADR-060 | PIC Availability Guard Pattern | Accepted | - | - | ADR-060-pic-availability-guard-pattern.md |
| ADR-061 | Unified ESP8266/ESP32 Platform Abstraction | Accepted | - | Supersedes ADR-001 | ADR-061-unified-esp8266-esp32-platform-abstraction.md |
| ADR-062 | — Retained discovery verification via wildcard subscribe with RAM-tuned buffer resize | Accepted | 2026-07-26 | - | ADR-062-retained-discovery-verification.md |
| ADR-063 | OTGW32 Hardware Support — Dual Build Targets with Runtime Feature Detection | Accepted | - | - | ADR-063-otgw32-hardware-support.md |
| ADR-064 | OT-Direct Operating Mode Architecture | Accepted | - | - | ADR-064-ot-direct-operating-mode-architecture.md |
| ADR-065 | — otgw-pic/ MQTT subtree as stable public topic API | Accepted | - | - | ADR-065-otgw-pic-mqtt-subtree.md |
| ADR-066 | Thermostat Auto-Detection and Master Mode | Accepted | - | - | ADR-066-thermostat-auto-detection-master-mode.md |
| ADR-067 | SSD1306Ascii Text-Only OLED Library | Accepted | - | - | ADR-067-ssd1306ascii-oled-library.md |
| ADR-068 | OT-Direct Schedule Tuning Constants | Accepted | - | - | ADR-068-ot-direct-schedule-tuning-constants.md |
| ADR-069 | SAT PID v3 Controller Implementation | Superseded | 2026-10-29 | Superseded by ADR-197 | ADR-069-sat-pid-v3-implementation.md |
| ADR-070 | SAT Memory Allocation Strategy | Accepted | - | - | ADR-070-sat-memory-allocation-strategy.md |
| ADR-071 | SAT Heating Curve Algorithm | Superseded | 2026-10-28 | Superseded by ADR-198 | ADR-071-sat-heating-curve-algorithm.md |
| ADR-072 | SAT Platform Compatibility Layer — ESP8266 vs. OTGW32 | Accepted | - | - | ADR-072-sat-platform-compatibility-layer.md |
| ADR-073 | SAT MQTT Topic Structure | Accepted | - | - | ADR-073-sat-mqtt-topic-structure.md |
| ADR-074 | ADR Audit — SAT Integration Phase | Accepted | - | - | ADR-074-adr-audit-sat-integration-phase.md |
| ADR-075 | WiFi Reconnect Timeout Tuning | Accepted | - | Supersedes ADR-047 | ADR-075-wifi-reconnect-timeout-tuning.md |
| ADR-076 | SAT OPV (Optimal Valve Position) Calibration | Accepted | - | - | ADR-076-sat-opv-calibration.md |
| ADR-077 | Streaming MQTT HA Discovery Architecture | Accepted | - | - | ADR-077-streaming-mqtt-ha-discovery-architecture.md |
| ADR-078 | MQTT Sub-command Dispatch Tables | Accepted | 2026-04-19 | - | ADR-078-mqtt-subcommand-dispatch-tables.md |
| ADR-079 | Per-component Type Headers (amendment to ADR-051) | Accepted | 2026-04-19 | - | ADR-079-per-component-state-settings-headers.md |
| ADR-080 | Binding ADR rules must have a CI gate | Accepted | 2026-04-19 | - | ADR-080-binding-adr-rules-must-have-a-ci-gate.md |
| ADR-081 | Types merge into `<Component>stuff.h` when both headers exist (amendment to ADR-079) | Accepted | 2026-04-19 | - | ADR-081-types-merge-into-stuff-when-both-exist.md |
| ADR-082 | ESP8266 Arduino Core 2.7.4 LTS pin for the 2.0.0 line | Superseded | 2026-06-12 | Superseded by ADR-128 | ADR-082-esp8266-arduino-core-2.7.4-lts-pin.md |
| ADR-083 | PlatformIO as primary build system for dual-target firmware | Accepted | 2026-11-14 | Supersedes ADR-014 | ADR-083-platformio-as-primary-build-system.md |
| ADR-084 | Generic OT-bus state MQTT topics (amends ADR-065) | Accepted | 2026-04-24 | - | ADR-084-generic-ot-bus-state-topics.md |
| ADR-085 | SAT (Smart Autotune Thermostat) Integration | Accepted | 2026-04-02 | - | ADR-085-sat-smart-autotune-thermostat-integration.md |
| ADR-086 | — Time-boundary consume-on-read helpers MUST have exactly one call site | Accepted | - | - | ADR-086-time-boundary-single-caller-contract.md |
| ADR-087 | Frame Bridge Pattern: Raw OT Frames to PIC-Format Text | Accepted | 2026-04-04 | - | ADR-087-frame-bridge-pattern.md |
| ADR-088 | MQTT Status Burst Windowing and Post-Burst Cooldown | Accepted | 2026-04-26 | - | ADR-088-mqtt-status-burst-windowing-and-cooldown.md |
| ADR-089 | Heap Tier Machine Contract | Superseded | 2026-07-31 | Superseded by ADR-167 | ADR-089-heap-tier-machine-contract.md |
| ADR-090 | Re-entrancy Guard Pattern for Shared Scratch Buffers | Accepted | 2026-04-26 | - | ADR-090-re-entrancy-guard-pattern-shared-scratch-buffers.md |
| ADR-091 | Design-System Class Drift Gated by evaluate.py | Accepted | 2026-04-28 | - | ADR-091-design-system-class-drift-gated-by-evaluate-py.md |
| ADR-092 | — Adopt NimBLE-Arduino over Bluedroid for SAT BLE Scanner | Accepted | 2026-04-30 | - | ADR-092-adopt-nimble-arduino-over-bluedroid-for-sat-ble-scanner.md |
| ADR-093 | Home Assistant Discovery Retained-Config Orphan Cleanup | Accepted | 2026-05-01 | - | ADR-093-ha-discovery-retained-config-orphan-cleanup.md |
| ADR-094 | Home Assistant discovery state reconciliation on OTA upgrade (feature-2.0.0 port of ADR-067) | Accepted | - | - | ADR-094-ha-discovery-state-reconciliation-on-ota-upgrade.md |
| ADR-095 | bSeparateSources Makes Base and Source-Variant Entities Mutually Exclusive (feature-2.0.0 port of ADR-068) | Superseded | 2026-05-07 | Superseded by ADR-119 | ADR-095-bseparatesources-mutually-exclusive-base-and-source-variants.md |
| ADR-096 | MQTT Source-Subtopic Worldview Semantics | Superseded | 2026-05-19 | Superseded by ADR-103 | ADR-096-mqtt-source-topic-worldview-semantics.md |
| ADR-097 | MQTT Publish Gating by Source and Per-MsgID Slave-Echo Classification | Accepted | 2026-05-27 | - | ADR-097-mqtt-publish-gating-by-source-and-slave-echo.md |
| ADR-098 | MQTT Discovery Topic Sibling-Suffix Shape (Supersedes ADR-097) | Accepted | 2026-05-07 | Supersedes ADR-119 | ADR-098-mqtt-discovery-topic-sibling-suffix-shape.md |
| ADR-099 | — HA Discovery Friendly-Name Format | Accepted | - | - | ADR-099-ha-discovery-friendly-name-format.md |
| ADR-100 | JIT HA Discovery with Smart Reconnect (Port of dev ADR-073) | Superseded | 2026-08-07 | Superseded by ADR-174 | ADR-100-jit-ha-discovery-smart-reconnect.md |
| ADR-101 | Flat Per-Value MQTT Topics Over Aggregated JSON Payloads | Accepted | 2026-11-18 | - | ADR-101-flat-per-value-mqtt-topics-over-aggregated-json-payloads.md |
| ADR-102 | HA Entity Availability Reflects the MQTT Link, Not OpenTherm-Bus Liveness (2.0.0) | Accepted | 2026-05-16 | - | ADR-102-ha-availability-reflects-mqtt-link-not-ot-bus.md |
| ADR-103 | MQTT Source-Topic Worldview Routing — Proxy-Answer (no-B) Refinement | Accepted | 2026-05-19 | Supersedes ADR-096 | ADR-103-mqtt-source-topic-proxy-answer-routing.md |
| ADR-104 | MQTT Status Fan-Out — Drop Global Rate-Gate, Keep Per-Slot Heartbeat (2.0.0) | Accepted | 2026-05-21 | - | ADR-104-mqtt-status-fanout-drop-global-rate-gate.md |
| ADR-105 | MQTT — Publish HA-Core-Style Self-Describing Aliases for Capability, State, Type, and Fault Bits under `settings.mqtt.bPublishHaCoreAliases` | Superseded | 2026-05-21 | Superseded by ADR-106 | ADR-105-mqtt-ha-core-capability-flag-aliases.md |
| ADR-106 | MQTT Topic Naming Mode — New Self-Describing Names by Default, Legacy OT-Spec Names via `settings.mqtt.bUseLegacyOtTopics` (Mutually Exclusive) | Accepted | 2026-05-21 | Supersedes ADR-105 | ADR-106-mqtt-topic-naming-mode-new-default-legacy-toggle.md |
| ADR-107 | Emergency Heap Recovery Actions (2.0.0 platform variant) | Accepted | 2026-05-23 | - | ADR-107-emergency-heap-recovery-actions.md |
| ADR-108 | MQTT connect() socket timeout accepted as known main-loop sync-blocker (2.0.0) | Superseded | 2026-06-14 | Superseded by ADR-131 | ADR-108-mqtt-connect-socket-timeout-as-accepted-sync-blocker.md |
| ADR-109 | — ESP32 REST response coalescing buffer | Superseded | 2026-06-14 | Superseded by ADR-132 | ADR-109-esp32-rest-response-coalescing-buffer.md |
| ADR-110 | sat-pv-surplus-setpoint-boost | Accepted | 2026-06-14 | - | ADR-110-sat-pv-surplus-setpoint-boost.md |
| ADR-111 | SAT MQTT publish — on-change + jittered heartbeat | Accepted | 2026-05-26 | - | ADR-111-sat-mqtt-publish-on-change-and-jittered-heartbeat.md |
| ADR-112 | Pure JIT MQTT Discovery (2.0.0 sibling of dev ADR-073) | Accepted | 2026-05-27 | - | ADR-112-pure-jit-mqtt-discovery.md |
| ADR-113 | Hardware-type as codepath-selection contract | Accepted | 2026-05-29 | - | ADR-113-hardware-type-codepath-selection-contract.md |
| ADR-114 | OLED runtime detection decoupled from the board flag | Accepted | 2026-06-02 | - | ADR-114-oled-runtime-detection-decoupled-from-board-flag.md |
| ADR-115 | Per-Board Numeric Constants and Typedefs Live in boards.h | Accepted | 2026-05-30 | - | ADR-115-per-board-constants-in-boards-h.md |
| ADR-116 | MQTT On-Change Publishing as the Default with One-Time Interval Migration | Accepted | 2026-05-31 | - | ADR-116-mqtt-on-change-publishing-default.md |
| ADR-117 | SAT Simulation Contract — Bus Isolation, Boiler-Absence Availability, Command Trace | Accepted | 2026-06-16 | - | ADR-117-sat-simulation-contract.md |
| ADR-118 | Surface gateway overrides as distinct override state | Accepted | 2026-06-01 | - | ADR-118-surface-gateway-overrides-as-distinct-override-state.md |
| ADR-119 | MQTT Source-Topic Sibling-Suffix Shape (feature-2.0.0 port of ADR-070; renumbered from ADR-097) | Superseded | 2026-05-07 | Superseded by ADR-098; Supersedes ADR-095 | ADR-119-mqtt-source-topic-sibling-suffix-shape.md |
| ADR-120 | Platform Abstraction Headers Promoted to the src/libraries/Platform Library | Accepted | 2026-06-02 | - | ADR-120-platform-abstraction-promoted-to-library.md |
| ADR-121 | Per-Consumer Heap Gating for the WebSocket Live-Log vs MQTT Publish | Superseded | 2026-07-31 | Superseded by ADR-167 | ADR-121-per-consumer-heap-gating-websocket-vs-mqtt.md |
| ADR-122 | HA Discovery Five-Device Topology | Superseded | 2026-06-05 | Superseded by ADR-124 | ADR-122-ha-discovery-five-device-topology.md |
| ADR-123 | 2.0.0 Concurrency Model — FreeRTOS PIC Task + Event-Driven Async Networking (ESP32-S3 only, ESP8266 dropped) | Accepted | 2026-06-12 | - | ADR-123-2-0-0-concurrency-model-async-modernization.md |
| ADR-124 | HA Discovery Seven-Device Topology: Dedicated OT-Core and Sensors Devices, Gateway via_device Hub | Superseded | 2026-06-15 | Superseded by ADR-140; Supersedes ADR-122 | ADR-124-ha-discovery-seven-device-topology.md |
| ADR-125 | Combo ESP32-S3 board: one binary, runtime PIC/OTDirect selection | Superseded | 2026-06-10 | Superseded by ADR-126 | ADR-125-combo-esp32-pic-otdirect-board-boot-detection.md |
| ADR-126 | Fixed esp32-classic build supersedes combo runtime detection | Superseded | 2026-06-12 | Superseded by ADR-127; Supersedes ADR-125 | ADR-126-fixed-esp32-classic-build-supersedes-combo-runtime-detection.md |
| ADR-127 | Combo ESP32-S3 single binary revived: runtime PIC/OTDirect boot detection (supersedes ADR-126) | Accepted | 2026-06-12 | Supersedes ADR-126 | ADR-127-combo-esp32-s3-single-binary-revived-runtime-boot-detection.md |
| ADR-128 | Drop ESP8266 Support from the 2.0.0 Line (Supersedes ADR-082) | Accepted | 2026-06-12 | Supersedes ADR-082 | ADR-128-drop-esp8266-support-from-2-0-0.md |
| ADR-129 | OT-Frame Queue and OTGWState Mutex Foundation (ADR-123 Phase 1) | Accepted | 2026-06-14 | - | ADR-129-ot-frame-queue-and-state-mutex-foundation.md |
| ADR-130 | PIC-UART Dedicated FreeRTOS Task as Sole OTGWSerial Owner (ADR-123 Phase 1) | Accepted | 2026-06-13 | - | ADR-130-pic-uart-dedicated-task-sole-serial-owner.md |
| ADR-131 | MQTT Engine on espMqttClient: Async Connect, Single Publish Chokepoint (ADR-123 Phase 2) | Accepted | 2026-06-14 | Supersedes ADR-108 | ADR-131-mqtt-engine-espmqttclient-async.md |
| ADR-132 | HTTP Stack on ESPAsyncWebServer with an Imperative-Push to Async-Pull Bridge (ADR-123 Phase 3) | Accepted | 2026-06-14 | Supersedes ADR-109 | ADR-132-async-web-server-and-imperative-push-bridge.md |
| ADR-133 | WebSocket Live-Log on AsyncWebSocket at /ws on Port 80 (ADR-123 Phase 3, supersedes ADR-005) | Accepted | 2026-06-14 | Supersedes ADR-005 | ADR-133-websocket-live-log-on-asyncwebsocket-port-80.md |
| ADR-134 | OTA Upload Handler on AsyncWebServer onUpload (ADR-123 Phase 3, closes the OTA seam ADR-132 opened) | Accepted | 2026-06-14 | - | ADR-134-async-ota-upload-handler-on-asyncwebserver.md |
| ADR-135 | ESP32 TWDT is the Primary Watchdog, External 0x26 Chip Demoted to Optional Secondary (Amends ADR-011) | Accepted | 2026-06-14 | - | ADR-135-twdt-primary-watchdog-external-0x26-optional-secondary.md |
| ADR-136 | Retire / Simplify the WiFi-Reconnect, Webhook, and PIC PR= State Machines (ADR-123 Phase 4) | Accepted | 2026-06-14 | Supersedes ADR-048 | ADR-136-retire-simplify-wifi-webhook-pic-state-machines.md |
| ADR-137 | Defer Outbound HTTP Initiated From an Async Handler to loop() Context (Amends ADR-132) | Accepted | 2026-06-14 | - | ADR-137-defer-outbound-http-from-async-handlers.md |
| ADR-138 | PIC-UART Control-Method Park Handshake, TX Requeue-to-Front Ordering, and Progress-Path Heap-Gate Decision (Amends ADR-130 and ADR-133) | Accepted | 2026-06-14 | - | ADR-138-pic-uart-control-method-park-and-tx-ordering.md |
| ADR-139 | ETag + Bounded max-age as the Project-Wide Cache-Busting Standard for Web UI Static Assets (Retire ?v= Query Versioning and the Chunked Index Rewriter); Align AsyncTCP Task Config with the EMS-ESP32 Blueprint | Accepted | 2026-11-06 | Supersedes ADR-026 | ADR-139-etag-cache-busting-standard-and-asynctcp-task-config.md |
| ADR-140 | Single-Device HA Discovery Topology with Source-Prefix Entity Clustering in One Device (align 2.0.0 with the 1.6.x single-device model) | Amended | 2026-06-20 | Supersedes ADR-124 | ADR-140-single-device-ha-topology-entity-category-clustering.md |
| ADR-141 | Adopt ArduinoJson v7 for JSON on the ESP32-S3 2.0.0 line | Superseded | 2026-06-19 | Superseded by ADR-146; Supersedes ADR-042 | ADR-141-adopt-arduinojson-v7-esp32s3.md |
| ADR-142 | HA Discovery — Mark Unsupported MsgID Entities Unavailable via Availability List | Rejected | 2026-11-18 | - | ADR-142-ha-discovery-mark-unavailable-unsupported-msgids.md |
| ADR-143 | Telnet + ser2net transport on AsyncTCP (AsyncSimpleTelnet) to remove loop-task socket-write blocking | Accepted | 2026-06-17 | - | ADR-143-async-telnet-ser2net-transport-asynctcp.md |
| ADR-144 | Move the AsyncTCP service task to core 0 (amend ADR-139's core-1 pin); fix the under-load IDF Task-Watchdog reboot | Rejected | 2026-06-18 | - | ADR-144-asynctcp-task-core-affinity-move-to-core-0.md |
| ADR-145 | Serve REST JSON via a chunked, pull-based response that re-serializes per TCP window (no whole-response buffer) | Superseded | 2026-06-18 | Superseded by ADR-146 | ADR-145-chunked-pull-json-response-streaming.md |
| ADR-146 | Revert ADR-141: remove ArduinoJson, return to a hand-rolled streaming JSON writer (JsonEmit) on the ESP32-S3 REST path | Accepted | 2026-06-19 | Supersedes ADR-141, ADR-145 | ADR-146-revert-adr141-streaming-jsonemit-rest-esp32s3.md |
| ADR-147 | ESP32-S3 platform limits for concurrent webui static-file serving: keep LittleFS, guard the file-serve path, adopt the AsyncTCP config block (TASK-879) | Accepted | 2026-11-06 | - | ADR-147-esp32s3-platform-limits-concurrent-webui-static-serving.md |
| ADR-148 | BLE Sensors as Separate Home Assistant Child Devices via via_device (amend ADR-140's single-device rule for BLE probes only) | Accepted | 2026-06-20 | - | ADR-148-ble-sensors-as-ha-child-devices-via-device.md |
| ADR-149 | Accept the LWIP TCP-pcb connection ceiling on the ESP32-S3: keep the app-level connection mitigations, do not raise CONFIG_LWIP_MAX_ACTIVE_TCP (TASK-884) | Accepted | 2026-06-20 | - | ADR-149-accept-lwip-tcp-pcb-connection-ceiling-esp32s3.md |
| ADR-150 | SAT Per-Heating-System COLD_SETPOINT (Active Boiler-Off Cutoff on Low Demand) | Superseded | 2026-10-24 | Superseded by ADR-195 | ADR-150-sat-per-heating-system-cold-setpoint-boiler-off-cutoff.md |
| ADR-151 | — BLE Name Capture Stays on the Passive-Continuous Scan (Active-Scan Burst Rejected) | Accepted | 2026-06-22 | - | ADR-151-ble-hybrid-passive-continuous-with-on-demand-active-burst.md |
| ADR-152 | Coexisting v2 Web UI selected by a device-wide setting | Superseded | 2026-10-15 | Superseded by ADR-192 | ADR-152-coexisting-v2-web-ui-device-wide-default-setting.md |
| ADR-153 | — SAT BLE Adds Plaintext Xiaomi MiBeacon (0xFE95); Encrypted MiBeacon Deferred to a Gated Phase 2 | Accepted | 2026-07-04 | - | ADR-153-sat-ble-mibeacon-plaintext-defer-encrypted.md |
| ADR-154 | — Encrypted Xiaomi MiBeacon (v4/v5) via mbedtls AES-CCM with Per-Roster-Slot Bindkey Secret Storage | Accepted | 2026-07-04 | - | ADR-154-mibeacon-encrypted-aesccm-per-slot-bindkey.md |
| ADR-155 | v2 Web UI Connectivity Model — Two-Link OT Bus, MODE Separated from HEALTH, Five-State Vocabulary | Accepted | 2026-12-23 | - | ADR-155-v2-webui-connectivity-two-link-ot-bus.md |
| ADR-156 | Unified Off/Heat/Cool Home Assistant Climate Entity Derived from OpenTherm Status Bits | Accepted | 2026-06-27 | - | ADR-156-ha-climate-heat-cool-from-ot-status-bits.md |
| ADR-157 | SAT Heating-Source Selection Is Manual Configuration; Auto-Detect Is a Non-Control Hint | Accepted | 2026-06-29 | - | ADR-157-sat-heating-source-manual-config-auto-detect-is-non-control-hint.md |
| ADR-158 | Combo board: add the LOLIN S3 Mini Pro as a third boot-detected Classic variant | Accepted | 2026-06-29 | - | ADR-158-combo-s3-mini-pro-classic-variant-boot-detection.md |
| ADR-159 | Symmetric Presence-Gating of the External 0x26 Watchdog (Amends ADR-135) | Accepted | 2026-07-04 | - | ADR-159-symmetric-0x26-watchdog-presence-gating.md |
| ADR-160 | Combo board: AUTO hardware detection re-probes every boot and never persists its verdict | Superseded | 2026-07-04 | Superseded by ADR-164 | ADR-160-combo-auto-board-detect-per-boot-no-persist.md |
| ADR-161 | Dedicated REST Endpoint for the SAT BLE Sensor Roster with a Write-Only Per-Slot Secret | Accepted | 2026-07-04 | - | ADR-161-ble-roster-rest-endpoint-write-only-secret.md |
| ADR-162 | Sanctioned SAT Force-Boiler Test Hook in Production Firmware | Accepted | 2026-07-04 | - | ADR-162-sat-force-boiler-test-hook.md |
| ADR-163 | Web UI Static Assets Use Cache-Control: no-cache (Always-Revalidate via ETag); Amends ADR-139's Bounded max-age | Accepted | 2026-06-30 | - | ADR-163-web-asset-cache-control-no-cache-amends-adr139.md |
| ADR-164 | Combo AUTO board detection persists its PIC verdict once (supersedes ADR-160) | Superseded | 2026-10-25 | Superseded by ADR-201; Supersedes ADR-160 | ADR-164-combo-auto-board-detect-persist-once-supersedes-adr160.md |
| ADR-165 | Optimal request parallelism on ESP32-S3 v2 Web UI/REST: N*=2 confirmed by two-phase load test (TASK-1015) | Superseded | 2026-11-26 | Superseded by ADR-300 | ADR-165-optimal-request-parallelism-esp32s3-webui-rest.md |
| ADR-166 | Single-app-slot boards: firmware/app OTA is USB-only, filesystem OTA stays on WiFi | Superseded | 2026-10-15 | Superseded by ADR-191 | ADR-166-single-app-slot-ota-policy.md |
| ADR-167 | Retire the ESP8266-Era Heap Tier Machine and Per-Consumer Gating on the ESP32-S3-Only Dev Branch | Accepted | 2026-07-31 | Supersedes ADR-089, ADR-121 | ADR-167-esp32s3-heap-tier-gating-removal-supersedes-adr089-adr121.md |
| ADR-168 | PIC Serial Link Binds Native UART0 on GPIO43/44; IDF Console Muted on the PIC Path | Accepted | 2026-10-15 | - | ADR-168-pic-serial-native-uart0-and-idf-console-mute.md |
| ADR-169 | PSRAM-Aware BLE Default with a No-PSRAM Instability-Consent Gate | Superseded | 2026-11-18 | Superseded by ADR-222 | ADR-169-psram-aware-ble-default-with-no-psram-consent-gate.md |
| ADR-170 | Unconditional Daily Drip Republish Replaces the Automatic Discovery-Verify Readback | Accepted | 2026-10-15 | - | ADR-170-daily-drip-republish-replaces-discovery-verify-readback.md |
| ADR-171 | Boot and Republish Discovery Queues Share One Non-OT ID Set | Accepted | 2026-10-15 | - | ADR-171-non-ot-discovery-single-source.md |
| ADR-172 | Rate-Limit the UI-Polled REST Endpoints with RFC 9457 429 Responses | Accepted | 2026-10-15 | - | ADR-172-rate-limit-ui-polled-rest-endpoints.md |
| ADR-173 | Client Poll Pacing, Locally-Ticked Device Clock, and 429 Pause in the v2 Web UI | Accepted | 2026-10-15 | - | ADR-173-client-poll-pacing-local-clock-429-rephase.md |
| ADR-174 | Republish on-change gated MQTT state when Home Assistant comes back online | Accepted | 2026-11-18 | Supersedes ADR-100 | ADR-174-republish-on-change-gated-mqtt-state-when-home-assistant-comes-back-online.md |
| ADR-175 | Gate the OT coverage fixture on a lossless evidence source | Accepted | 2026-10-15 | - | ADR-175-gate-the-ot-coverage-fixture-on-a-lossless-evidence-source.md |
| ADR-176 | Publish a firmware-integrated cumulative DHW water total for the Home Assistant Energy dashboard | Accepted | 2026-10-01 | - | ADR-176-publish-a-firmware-integrated-cumulative-dhw-water-total-for-the-home-assistant-energy-dashboard.md |
| ADR-177 | Keep the PIC byte stream verbatim from the serial task to every consumer | Accepted | 2026-11-07 | - | ADR-177-keep-the-pic-byte-stream-verbatim-from-the-serial-task-to-every-consumer.md |
| ADR-178 | Widen the SAT area-sensor reference to accept a Bluetooth sensor address alongside a Dallas address | Accepted | 2026-10-15 | - | ADR-178-widen-the-sat-area-sensor-reference-to-accept-a-ble-mac-alongside-a-dallas-address.md |
| ADR-179 | Name the owner of the OpenTherm control setpoint while SAT is enabled | Accepted | 2026-11-15 | - | ADR-179-name-the-owner-of-the-opentherm-control-setpoint-while-sat-is-enabled.md |
| ADR-180 | Keep the Arduino String class out of hot-path source files | Accepted | 2026-10-01 | - | ADR-180-keep-the-arduino-string-class-out-of-hot-path-source-files.md |
| ADR-181 | Count only boiler Read-Ack frames into the DHW water total, not the PIC PS=1 summary | Accepted | 2026-10-01 | - | ADR-181-count-only-boiler-read-ack-frames-into-the-dhw-water-total-not-the-pic-ps-1-summary.md |
| ADR-182 | Announce the DHW water total just in time, after the first MsgID 19 sample of a boot | Accepted | 2026-10-15 | - | ADR-182-announce-the-dhw-water-total-just-in-time-after-the-first-msgid-19-sample-of-a-boot.md |
| ADR-183 | Record what an unclean reboot does to the persisted DHW water total | Accepted | 2026-10-01 | - | ADR-183-record-what-an-unclean-reboot-does-to-the-persisted-dhw-water-total.md |
| ADR-184 | Queue the classic UI's API requests at two in flight | Accepted | 2026-10-02 | - | ADR-184-queue-the-classic-ui-s-api-requests-at-two-in-flight.md |
| ADR-185 | Make the NimBLE observer-only host trims effective through a project sdkconfig.h wrapper | Accepted | 2026-10-04 | - | ADR-185-make-the-nimble-observer-only-host-trims-effective-through-a-project-sdkconfig-h-wrapper.md |
| ADR-186 | Vendor espMqttClient and make its socket write non-blocking | Accepted | 2026-10-05 | - | ADR-186-vendor-espmqttclient-and-make-its-socket-write-non-blocking.md |
| ADR-187 | Track upstream espMqttClient in the vendored copy instead of pinning 1.7.2 | Accepted | 2026-10-05 | - | ADR-187-track-upstream-espmqttclient-in-the-vendored-copy-instead-of-pinning-1-7-2.md |
| ADR-188 | Cap the web connections that hold send data, so a request storm cannot starve the receive path | Accepted | 2026-11-07 | - | ADR-188-cap-the-web-connections-that-hold-send-data-so-a-request-storm-cannot-starve-the-receive-path.md |
| ADR-189 | Abort a web connection on the ack timeout instead of closing it gracefully | Accepted | 2026-10-06 | - | ADR-189-abort-a-web-connection-on-the-ack-timeout-instead-of-closing-it-gracefully.md |
| ADR-190 | Build the LittleFS image from a minified staging copy of the web assets | Accepted | 2026-11-14 | - | ADR-190-build-the-littlefs-image-from-a-minified-staging-copy-of-the-web-assets.md |
| ADR-191 | Update firmware over WiFi on 4MB boards through a safeboot factory partition | Accepted | 2026-10-15 | Supersedes ADR-166 | ADR-191-update-firmware-over-wifi-on-4mb-boards-through-a-safeboot-factory-partition.md |
| ADR-192 | Ship only the v2 web UI on the 2.0.0 line | Accepted | 2026-11-06 | Supersedes ADR-152 | ADR-192-ship-only-the-v2-web-ui-on-the-2-0-0-line.md |
| ADR-193 | Keep a bounded 24 h Monitor graph history on the device | Accepted | 2026-11-18 | - | ADR-193-keep-a-bounded-24-h-monitor-graph-history-on-the-device.md |
| ADR-194 | Serve static text assets without an upload role from firmware flash | Accepted | 2026-10-23 | - | ADR-194-serve-static-text-assets-without-an-upload-role-from-firmware-flash.md |
| ADR-195 | SAT cold state and CH-enable rule (proposed successor to ADR-150) | Superseded | 2026-10-29 | Superseded by ADR-199; Supersedes ADR-150 | ADR-195-sat-cold-state-and-ch-enable-rule-supersedes-adr-150.md |
| ADR-196 | SAT behaviour ground truth: Sergeant D's recorded decisions, then pinned thermo-nova, then specs, then firmware | Superseded | 2026-11-21 | Superseded by ADR-292 | ADR-196-sat-behaviour-ground-truth-sergeant-d-s-recorded-decisions-then-pinned-thermo-nova-then-specs-then-firmware.md |
| ADR-197 | SAT PID v3 controller (proposed successor to ADR-069) | Accepted | 2026-12-25 | Supersedes ADR-069 | ADR-197-sat-pid-v3-controller-supersedes-adr-069.md |
| ADR-198 | SAT heating curve (proposed successor to ADR-071) | Accepted | 2026-12-25 | Supersedes ADR-071 | ADR-198-sat-heating-curve-supersedes-adr-071.md |
| ADR-199 | SAT cold state and CH-enable rule (supersedes ADR-195) | Accepted | 2026-11-16 | Supersedes ADR-195 | ADR-199-sat-cold-state-and-ch-enable-rule-supersedes-adr-195.md |
| ADR-200 | GPIO output trigger bit indexes the MsgID 0 status word (proposed successor to ADR-022) | Accepted | 2026-10-24 | Supersedes ADR-022 | ADR-200-gpio-output-trigger-bit-indexes-the-msgid-0-status-word-supersedes-adr-022.md |
| ADR-201 | Combo board detection persists only a positive PIC verdict and re-probes every boot (supersedes ADR-164) | Accepted | 2026-10-25 | Supersedes ADR-164 | ADR-201-combo-board-detection-persists-only-a-positive-pic-verdict-and-re-probes-every-boot-supersedes-adr-164.md |
| ADR-202 | Replace the two capture scripts with one Python capture tool behind thin launchers | Accepted | 2026-11-02 | - | ADR-202-replace-the-two-capture-scripts-with-one-python-capture-tool-behind-thin-launchers.md |
| ADR-203 | SAT sends CS MM and CH on every control update (supersedes ADR-199 decision 4) | Accepted | 2026-12-26 | - | ADR-203-sat-sends-cs-mm-and-ch-on-every-control-update-supersedes-adr-199-decision-4.md |
| ADR-204 | SAT PID reset triggers (supersedes ADR-197 decision 8) | Accepted | 2026-11-18 | - | ADR-204-sat-pid-reset-triggers-supersedes-adr-197-decision-8.md |
| ADR-205 | SAT heating curve self-tune: hourly evaluation, daily decision on the curve integral | Accepted | 2026-11-18 | - | ADR-205-sat-heating-curve-self-tune-hourly-evaluation-daily-decision-on-the-curve-integral.md |
| ADR-206 | REST API sets the telnet debug log flags by name from one shared table | Accepted | 2026-11-02 | - | ADR-206-rest-api-sets-the-telnet-debug-log-flags-by-name-from-one-shared-table.md |
| ADR-207 | SAT sends MM, the Immergas TP and CH on change, CS keeps the 5 s resend (partly supersedes ADR-203) | Accepted | 2026-11-14 | - | ADR-207-sat-sends-mm-the-immergas-tp-and-ch-on-change-cs-keeps-the-5-s-resend-partly-supersedes-adr-203.md |
| ADR-208 | OT-Direct gateway mode applies the CH= override to the relayed thermostat MsgID 0 | Superseded | 2026-11-11 | Superseded by ADR-229 | ADR-208-ot-direct-gateway-mode-applies-the-ch-override-to-the-relayed-thermostat-msgid-0.md |
| ADR-209 | Replay file lines may carry the otframes.log device time and the replay waits the recorded gap | Accepted | 2026-11-05 | - | ADR-209-replay-file-lines-may-carry-the-otframes-log-device-time-and-the-replay-waits-the-recorded-gap.md |
| ADR-210 | REST API streams the stored ESP32 core dump as an admin download | Accepted | 2026-11-05 | - | ADR-210-rest-api-streams-the-stored-esp32-core-dump-as-an-admin-download.md |
| ADR-211 | Skip the WiFi config portal on the boot after a WiFi supervisor restart | Accepted | 2026-11-08 | - | ADR-211-skip-the-wifi-config-portal-on-the-boot-after-a-wifi-supervisor-restart.md |
| ADR-212 | Load the Web UI assets natively behind a bounded server-side file queue | Accepted | 2026-11-07 | - | ADR-212-load-web-ui-assets-natively-behind-a-bounded-server-side-file-queue.md |
| ADR-213 | Record a local diagnostic event stream in a bounded on-device ring and stream it as a binary download | Superseded | 2026-11-25 | Superseded by ADR-268 | ADR-213-record-a-local-diagnostic-event-stream-in-a-bounded-on-device-ring-and-stream-it-as-a-binary-download.md |
| ADR-214 | Diagnostic recording identifies topics and settings by a 16-bit FNV-1a hash of the lowercased name (amends ADR-213 decision on the fixed id table) | Superseded | 2026-11-25 | Superseded by ADR-268 | ADR-214-diagnostic-recording-identifies-topics-and-settings-by-a-16-bit-fnv-1a-hash-of-the-lowercased-name-amends-adr-213-decision-on-the-fixed-id-table.md |
| ADR-215 | Serve each web page as one gzipped file with an ETag (partly supersedes ADR-139, ADR-190 and ADR-192) | Accepted | 2026-11-07 | - | ADR-215-serve-each-web-page-as-one-gzipped-file-with-an-etag.md |
| ADR-216 | Cap each web connection's lwIP send queue at two segments | Accepted | 2026-11-07 | - | ADR-216-cap-each-web-connection-s-lwip-send-queue-at-two-segments.md |
| ADR-217 | While SAT is enabled, the Classic port 25238 bridge filters inbound lines and drops CV control commands and binary data | Accepted | 2026-11-07 | - | ADR-217-while-sat-is-enabled-the-classic-port-25238-bridge-filters-inbound-lines-and-drops-cv-control-commands-and-binary-data.md |
| ADR-218 | Allow outbound TLS client requests on boards with PSRAM, inbound stays plain HTTP (amends ADR-003) | Accepted | 2026-11-26 | - | ADR-218-allow-outbound-tls-client-requests-on-boards-with-psram-inbound-stays-plain-http-amends-adr-003.md |
| ADR-219 | Translate the web UI with a t() helper, English built in, NL and DE packs on LittleFS | Accepted | 2026-11-08 | - | ADR-219-translate-the-web-ui-with-a-t-helper-english-built-in-nl-and-de-packs-on-littlefs.md |
| ADR-220 | Language packs use the i18next v4 JSON file format; Weblate opens once NL and DE run (amends ADR-219) | Accepted | 2026-11-08 | - | ADR-220-language-packs-use-the-i18next-v4-json-file-format-weblate-opens-once-nl-and-de-run-amends-adr-219.md |
| ADR-221 | Language packs may be gzipped on LittleFS (amends ADR-194 for language packs only) | Accepted | 2026-11-08 | - | ADR-221-language-packs-may-be-gzipped-on-littlefs-amends-adr-194-for-language-packs-only.md |
| ADR-222 | On boards without PSRAM BLE starts off and warns when the user enables it | Superseded | 2026-11-18 | Superseded by ADR-257; Supersedes ADR-169 | ADR-222-on-boards-without-psram-ble-starts-off-and-warns-when-the-user-enables-it.md |
| ADR-223 | OT-Direct gateway mode answers a TT= or TC= override to the thermostat only, like the PIC | Accepted | 2026-11-09 | - | ADR-223-ot-direct-gateway-mode-answers-a-tt-override-to-the-thermostat-only-like-the-pic.md |
| ADR-224 | OT-Direct gateway mode reads the return temperature in a supported thermostat slot and answers that read from the boiler cache | Accepted | 2026-11-10 | - | ADR-224-ot-direct-gateway-mode-reads-the-return-temperature-in-a-supported-thermostat-slot-and-answers-that-read-from-the-boiler-cache.md |
| ADR-225 | Raise the ESP32-S3 IPC task stack to 1280 B by linking our own copy of the IDF esp_ipc.c | Accepted | 2026-11-12 | - | ADR-225-raise-the-esp32-s3-ipc-task-stack-to-1280-b-by-linking-our-own-copy-of-the-idf-esp-ipc-c.md |
| ADR-226 | Use acorn and eslint-scope as test-only dependencies for a parser-based undefined-name gate on the web UI | Accepted | 2026-11-10 | - | ADR-226-use-acorn-and-eslint-scope-as-test-only-dependencies-for-a-parser-based-undefined-name-gate-on-the-web-ui.md |
| ADR-228 | SAT heating curve self-tune splits the signal into warm-up and floating phases and changes the coefficient only when both agree | Accepted | 2026-11-18 | - | ADR-228-sat-heating-curve-self-tune-splits-the-signal-into-warm-up-and-floating-phases-and-changes-the-coefficient-only-when-both-agree.md |
| ADR-229 | OT-Direct gateway mode rewrites MsgID 0 bits 1, 2, 4, 5 and 6 of the relayed thermostat status like the PIC | Accepted | 2026-11-11 | Supersedes ADR-208 | ADR-229-ot-direct-gateway-mode-rewrites-msgid-0-bits-1-2-4-5-and-6-of-the-relayed-thermostat-status-like-the-pic.md |
| ADR-230 | SAT heating curve self-tune: the floating phase needs one hour of data to vote (amends ADR-228) | Accepted | 2026-11-18 | - | ADR-230-sat-heating-curve-self-tune-the-floating-phase-needs-one-hour-of-data-to-vote-amends-adr-228.md |
| ADR-231 | SAT heating curve self-tune: PWM ticks on a gas boiler count for the warm-up phase; hybrid and heat pump PWM hours are logged, not used | Accepted | 2026-11-14 | - | ADR-231-sat-heating-curve-self-tune-pwm-ticks-on-a-gas-boiler-count-for-the-warm-up-phase-hybrid-and-heat-pump-pwm-hours-are-logged-not-used.md |
| ADR-232 | Patch AsyncTCP 3.4.10 with upstream fix 7befe25 at build time through the patch_pio_libs pre-hook | Accepted | 2026-11-13 | - | ADR-232-patch-asynctcp-3-4-10-with-upstream-fix-7befe25-at-build-time-through-the-patch-pio-libs-pre-hook.md |
| ADR-233 | Keep settings.ini, the reboot counter and the reboot log in an RTC snapshot during a filesystem OTA | Accepted | 2026-11-14 | - | ADR-233-keep-settings-ini-the-reboot-counter-and-the-reboot-log-in-an-rtc-snapshot-during-a-filesystem-ota.md |
| ADR-234 | SAT heating curve self-tune: a 60 min hour counts when at least 90 % of its expected ticks are clean; excluded ticks stay out of the mean (amends ADR-205 decision 2) | Accepted | 2026-11-17 | - | ADR-234-sat-heating-curve-self-tune-a-60-min-hour-counts-when-at-least-90-of-its-expected-ticks-are-clean-excluded-ticks-stay-out-of-the-mean-amends-adr-205-decision-2.md |
| ADR-235 | SAT sends CS= on change with a 30 s repeat (supersedes the CS part of ADR-207 and ADR-203) | Accepted | 2026-11-15 | - | ADR-235-sat-sends-cs-on-change-with-a-30-s-repeat-supersedes-the-cs-part-of-adr-207-and-adr-203.md |
| ADR-236 | SAT leaves PWM for continuous only when the flow stays at least 3.0 C under the request for 180 s, thermo-nova's underheat exit | Accepted | 2026-11-25 | - | ADR-236-sat-leaves-pwm-for-continuous-when-the-flame-is-on-and-the-request-stays-above-the-flow-for-60-s-replaces-the-thermo-nova-underheat-exit.md |
| ADR-237 | Run the PlatformIO buildfs step in its own build directory so firmware objects survive between builds | Accepted | 2026-11-25 | - | ADR-237-run-the-platformio-buildfs-step-in-its-own-build-directory-so-firmware-objects-survive-between-builds.md |
| ADR-238 | On the ESP32-S3 the triple-reset WiFi recovery counts reset-button presses and power-ons alike | Accepted | 2026-11-14 | Supersedes ADR-043 | ADR-238-on-the-esp32-s3-the-triple-reset-wifi-recovery-counts-reset-button-presses-and-power-ons-alike.md |
| ADR-239 | The main firmware keeps its RTC_NOINIT records out of the first 32 bytes of RTC slow memory, which the safeboot updater owns | Accepted | 2026-12-25 | - | ADR-239-the-main-firmware-keeps-its-rtc-noinit-records-out-of-the-first-32-bytes-of-rtc-slow-memory-which-the-safeboot-updater-owns.md |
| ADR-240 | A web connection that is not ESTABLISHED and holds no payload does not count towards the ADR-188 send cap | Accepted | 2026-11-15 | - | ADR-240-a-web-connection-that-is-not-established-and-holds-no-payload-does-not-count-towards-the-adr-188-send-cap.md |
| ADR-241 | OT-Direct master mode relays the thermostat's writes to the boiler in the next free master slot and returns the boiler's answer (amends ADR-066) | Superseded | 2026-12-23 | Superseded by ADR-376 | ADR-241-ot-direct-master-mode-relays-the-thermostat-s-writes-to-the-boiler-in-the-next-free-master-slot-and-returns-the-boiler-s-answer-amends-adr-066.md |
| ADR-242 | OT-Direct state has one writer: commands from other tasks run on the loop task through an ordered text ring | Accepted | 2026-11-15 | - | ADR-242-ot-direct-state-has-one-writer-commands-from-other-tasks-run-on-the-loop-task-through-an-ordered-text-ring.md |
| ADR-243 | OT-Direct master mode keeps the thermostat interface on by default (bEnableSlave true, amends ADR-066) | Accepted | 2026-11-15 | - | ADR-243-ot-direct-master-mode-keeps-the-thermostat-interface-on-by-default-benableslave-true-amends-adr-066.md |
| ADR-244 | A PR= report command passes the SAT simulation gate on the PIC serial path (amends ADR-117) | Accepted | 2026-11-15 | - | ADR-244-a-pr-report-command-passes-the-sat-simulation-gate-on-the-pic-serial-path-amends-adr-117.md |
| ADR-245 | On boards with PSRAM the Monitor graph history keeps 7 days; a response holds at most 1008 slots and a longer window is thinned (amends ADR-193) | Accepted | 2026-11-18 | - | ADR-245-on-boards-with-psram-the-monitor-graph-history-keeps-7-days-a-response-holds-at-most-1008-slots-and-a-longer-window-is-thinned-amends-adr-193.md |
| ADR-246 | When the reboot log does not fit the filesystem-OTA RTC snapshot, keep its newest whole lines (amends ADR-233) | Accepted | 2026-11-15 | - | ADR-246-when-the-reboot-log-does-not-fit-the-filesystem-ota-rtc-snapshot-keep-its-newest-whole-lines-amends-adr-233.md |
| ADR-247 | The settings help and the built-in replay fixture may be stored deflated in firmware flash (amends ADR-194) | Accepted | 2026-11-15 | - | ADR-247-the-settings-help-and-the-built-in-replay-fixture-may-be-stored-deflated-in-firmware-flash-amends-adr-194.md |
| ADR-248 | The Home Assistant climate entity follows SAT while SAT is enabled, with a fixed discovery and routing in the firmware | Accepted | 2026-11-15 | - | ADR-248-the-home-assistant-climate-entity-follows-sat-while-sat-is-enabled-with-a-fixed-discovery-and-routing-in-the-firmware.md |
| ADR-249 | SAT switches from continuous to PWM when the flow stays 1.5 C above the request for 30 s, with its own margin setting (supersedes the entry-22 rule) | Superseded | 2026-12-11 | Superseded by ADR-305 | ADR-249-sat-switches-from-continuous-to-pwm-when-the-flow-stays-1-5-c-above-the-request-for-30-s-with-its-own-margin-setting-supersedes-the-entry-22-rule.md |
| ADR-250 | SAT tolerance band: at target + 0.1 C the CH bit goes off while PWM stays active, after a 180 s minimum burn; heating resumes below target - 0.1 C | Accepted | 2026-12-26 | - | ADR-250-sat-tolerance-band-at-target-0-1-c-the-ch-bit-goes-off-while-pwm-stays-active-after-a-180-s-minimum-burn-heating-resumes-below-target-0-1-c.md |
| ADR-251 | MsgID 3 plays no part in SAT PWM; the boiler's slave configuration no longer gates the continuous-to-PWM switch (amends ADR-249) | Accepted | 2026-11-17 | - | ADR-251-msgid-3-plays-no-part-in-sat-pwm-the-boiler-s-slave-configuration-no-longer-gates-the-continuous-to-pwm-switch-amends-adr-249.md |
| ADR-252 | Every SAT heating start runs in PWM first and no PWM to continuous switch fires within 60 s after the flame lights | Superseded | 2026-11-28 | Superseded by ADR-305 | ADR-252-every-sat-heating-start-runs-in-pwm-first-and-no-pwm-to-continuous-switch-fires-within-60-s-after-the-flame-lights.md |
| ADR-253 | SAT tolerance band restarts below target + 0.1 after a 600 s minimum CH-off (partly supersedes ADR-250) | Accepted | 2026-11-16 | - | ADR-253-sat-tolerance-band-restarts-below-target-0-1-after-a-600-s-minimum-ch-off-partly-supersedes-adr-250.md |
| ADR-254 | SAT switches from continuous to PWM when the flow stays 2 C above the request for 60 s, and a stored old default of 1.5 C migrates once (partly supersedes ADR-249) | Superseded | 2026-12-11 | Superseded by ADR-305 | ADR-254-sat-switches-from-continuous-to-pwm-when-the-flow-stays-2-c-above-the-request-for-60-s-and-a-stored-old-default-of-1-5-c-migrates-once-partly-supersedes-adr-249.md |
| ADR-255 | The HA simulation switch has a second availability topic and is unavailable while a boiler answers (partly supersedes ADR-102) | Accepted | 2026-11-18 | - | ADR-255-the-ha-simulation-switch-has-a-second-availability-topic-and-is-unavailable-while-a-boiler-answers-partly-supersedes-adr-102.md |
| ADR-256 | The Monitor graph history stores the SAT target in its own column; a slot grows from 14 to 16 bytes (amends ADR-193 and ADR-245) | Accepted | 2026-11-18 | - | ADR-256-the-monitor-graph-history-stores-the-sat-target-in-its-own-column-a-slot-grows-from-14-to-16-bytes-amends-adr-193-and-adr-245.md |
| ADR-257 | On boards without PSRAM BLE cannot be switched on; the firmware refuses it and the warning is gone (supersedes ADR-222) | Accepted | 2026-11-18 | Supersedes ADR-222 | ADR-257-on-boards-without-psram-ble-cannot-be-switched-on-the-firmware-refuses-it-and-the-warning-is-gone-supersedes-adr-222.md |
| ADR-258 | A WiFi probe that cannot run for lack of memory counts as dead when the largest free block is under 4 KB | Accepted | 2026-11-18 | - | ADR-258-a-wifi-probe-that-cannot-run-for-lack-of-memory-counts-as-dead-when-the-largest-free-block-is-under-4-kb.md |
| ADR-259 | SAT halves the PID integral once when the error leaves the deadband and holds it, for the main and the zone PIDs (amends ADR-197) | Accepted | 2026-11-18 | - | ADR-259-sat-halves-the-pid-integral-once-when-the-error-leaves-the-deadband-and-holds-it-for-the-main-and-the-zone-pids-partly-supersedes-adr-197.md |
| ADR-260 | SAT heating curve self-tune decides every counted hour on a 12-hour window with a 0.05 step (supersedes the timing of ADR-205, ADR-228 and ADR-230) | Accepted | 2026-11-19 | - | ADR-260-sat-heating-curve-self-tune-decides-every-counted-hour-on-a-12-hour-window-with-a-0-05-step-supersedes-the-timing-of-adr-205-adr-228-and-adr-230.md |
| ADR-261 | The WiFi dead-link streak continues across a re-association while the heap is starved (amends ADR-258) | Accepted | 2026-11-25 | - | ADR-261-the-wifi-dead-link-streak-continues-across-a-re-association-while-the-heap-is-starved-amends-adr-258.md |
| ADR-262 | The web UI checks the GitHub releases API from the browser for a newer firmware; the gateway makes no outbound request; off by default with a one-time question | Accepted | 2026-11-19 | - | ADR-262-the-web-ui-checks-the-github-releases-api-from-the-browser-for-a-newer-firmware-the-gateway-makes-no-outbound-request-off-by-default-with-a-one-time-question.md |
| ADR-263 | BLE and remote telemetry buffers may be allocated once from PSRAM at init (partly supersedes ADR-053) | Accepted | 2026-11-20 | - | ADR-263-ble-and-remote-telemetry-buffers-may-be-allocated-once-from-psram-at-init-partly-supersedes-adr-053.md |
| ADR-264 | Take espMqttClient from our fork as a vendored copy of a pinned fork tag (partly supersedes ADR-187, amends ADR-186) | Accepted | 2026-11-20 | - | ADR-264-take-espmqttclient-from-our-fork-as-a-vendored-copy-of-a-pinned-fork-tag-partly-supersedes-adr-187-amends-adr-186.md |
| ADR-265 | Pace every deferrable MQTT bulk publisher through one shared pacer that limits packets per flush | Accepted | 2026-11-26 | - | ADR-265-pace-every-deferrable-mqtt-bulk-publisher-through-one-shared-pacer-that-limits-packets-per-flush.md |
| ADR-266 | Turn Nagle on for the espMqttClient socket, so one MQTT loop hands lwIP 2-3 segments instead of 16 | Accepted | 2026-11-25 | - | ADR-266-bound-the-lwip-segments-one-espmqttclient-loop-creates-with-nagle-on-the-mqtt-socket-and-a-per-loop-publish-cap-as-backstop.md |
| ADR-267 | Turn Nagle on for the WebSocket socket at connect so a slow reader cannot pin a full-segment buffer per small frame | Rejected | 2026-12-24 | - | ADR-267-turn-nagle-on-for-the-websocket-socket-at-connect-so-a-slow-reader-cannot-pin-a-full-segment-buffer-per-small-frame.md |
| ADR-268 | Retire diagRec: the remote telemetry recorder's local ring becomes the one local diagnostic recorder | Accepted | 2026-11-25 | Supersedes ADR-213, ADR-214 | ADR-268-retire-diagrec-the-remote-telemetry-recorder-s-local-ring-becomes-the-one-local-diagnostic-recorder.md |
| ADR-290 | Opt-in cloud telemetry from the gateway: outbound TLS to a self-hosted collection point, one compressed record a minute, bridge commands included | Superseded | 2026-11-20 | Superseded by ADR-218 | ADR-290-opt-in-cloud-telemetry-from-the-gateway.md |
| ADR-291 | The Monitor graph history stores the room SAT regulates on in its own column; a slot grows from 16 to 18 bytes (amends ADR-256) | Accepted | 2026-11-21 | - | ADR-291-the-monitor-graph-history-stores-the-room-sat-regulates-on-in-its-own-column-a-slot-grows-from-16-to-18-bytes-amends-adr-256.md |
| ADR-292 | SAT ground truth: our implementation and the recorded decisions are leading, Alex Wijn's SAT is a reference (supersedes ADR-196) | Accepted | 2026-11-21 | Supersedes ADR-196 | ADR-292-sat-ground-truth-our-implementation-and-the-recorded-decisions-are-leading-alex-wijn-s-sat-is-a-reference-supersedes-adr-196.md |
| ADR-293 | SAT regulates on one primary room temperature source with a fixed fallback order, and BLE feeds SAT only from the pinned sensor | Accepted | 2026-11-21 | - | ADR-293-sat-regulates-on-one-primary-room-temperature-source-with-a-fixed-fallback-order-and-ble-feeds-sat-only-from-the-pinned-sensor.md |
| ADR-294 | Frost guard: with SAT off and no thermostat on the bus the gateway sends CS=30 with CH=1 while the measured room is at or below 6 C, until 7 C | Accepted | 2026-11-26 | - | ADR-294-frost-guard-with-sat-off-and-no-thermostat-on-the-bus-the-gateway-sends-cs-30-with-ch-1-while-the-measured-room-is-at-or-below-6-c-until-7-c.md |
| ADR-295 | Emergency heap recovery drops the /ws clients by aborting their TCP connections instead of a WebSocket close (partly supersedes ADR-107 action 1) | Accepted | 2026-11-27 | - | ADR-295-emergency-heap-recovery-drops-the-ws-clients-by-aborting-their-tcp-connections-instead-of-a-websocket-close-partly-supersedes-adr-107-action-1.md |
| ADR-296 | SAT keeps one PWM ON clock per flame: a switch to continuous freezes it, a PWM re-entry resumes it, and the minimum burn counts from the real flame-on | Superseded | 2026-11-28 | Superseded by ADR-305 | ADR-296-sat-keeps-one-pwm-on-clock-per-flame-a-switch-to-continuous-freezes-it-a-pwm-re-entry-resumes-it-and-the-minimum-burn-counts-from-the-real-flame-on.md |
| ADR-297 | SAT's underheat exit counts only once the flame has burned 180 s; the at-max exit keeps only the 60 s start gate (amends ADR-236) | Accepted | 2026-11-25 | - | ADR-297-sat-s-underheat-exit-counts-only-once-the-flame-has-burned-180-s-the-at-max-exit-keeps-only-the-60-s-start-gate-amends-adr-236.md |
| ADR-298 | Grow the 4MB app slot to 2304K and shrink LittleFS to 704K, with a one-time USB migration (amends ADR-191) | Accepted | 2026-11-26 | - | ADR-298-grow-the-4mb-app-slot-to-2304k-and-shrink-littlefs-to-704k-with-a-one-time-usb-migration-amends-adr-191.md |
| ADR-299 | Remote telemetry is opt-in and asked: off by default, a No in the dialog is final, a switch-off in Settings is asked again only after a new release | Accepted | 2026-11-26 | - | ADR-299-remote-telemetry-is-opt-in-and-asked-off-by-default-a-no-in-the-dialog-is-final-a-switch-off-in-settings-is-asked-again-only-after-a-new-release.md |
| ADR-300 | Admit REST requests by measured memory need, up to 4 in flight (supersedes ADR-165, amends ADR-184) | Accepted | 2026-11-26 | Supersedes ADR-165 | ADR-300-admit-rest-requests-by-measured-memory-need-up-to-4-in-flight-supersedes-adr-165-amends-adr-184.md |
| ADR-301 | Patch ESPAsyncWebServer 3.11.2 so its mutex is a static FreeRTOS recursive mutex that cannot fail to be created, through patch_pio_libs like ADR-232 | Accepted | 2026-11-27 | - | ADR-301-patch-espasyncwebserver-3-11-2-so-its-mutex-is-a-static-freertos-recursive-mutex-that-cannot-fail-to-be-created-through-patch-pio-libs-like-adr-232.md |
| ADR-302 | Remote telemetry in the normal build: what is collected and never collected, consent with a version, 30-day retention, deletion on request, the collection point and the PSRAM gate | Accepted | 2026-11-27 | - | ADR-302-remote-telemetry-in-the-normal-build-what-is-collected-and-never-collected-consent-with-a-version-30-day-retention-deletion-on-request-the-collection-point-and-the-psram-gate.md |
| ADR-303 | BLE child-device entities in Home Assistant expire when their values stop, after 1260 s (partly supersedes ADR-102 for BLE sensors only) | Accepted | 2026-12-03 | - | ADR-303-ble-child-device-entities-in-home-assistant-expire-when-their-values-stop-after-1260-s-partly-supersedes-adr-102-for-ble-sensors-only.md |
| ADR-304 | One beta carries the ADR-298 guards, the new partition table and remote telemetry together (partly supersedes ADR-298 release order) | Rejected | 2026-11-27 | - | ADR-304-one-beta-carries-the-adr-298-guards-the-new-partition-table-and-remote-telemetry-together-partly-supersedes-adr-298-release-order.md |
| ADR-305 | SAT mode switching, exits and the end-of-cycle verdict follow thermo-nova: start in continuous, PWM after 3.0 C over for 60 s, no fail-safe and no start gate | Accepted | 2026-12-11 | Supersedes ADR-249, ADR-252, ADR-254, ADR-296 | ADR-305-sat-mode-switching-exits-and-the-end-of-cycle-verdict-follow-thermo-nova-start-in-continuous-pwm-after-3-0-c-over-for-60-s-no-fail-safe-and-no-start-gate.md |
| ADR-306 | SAT continuous-to-PWM margin is the user setting satpwmswitchmargin with default 3.0 (amends ADR-305) | Accepted | 2026-12-03 | - | ADR-306-sat-continuous-to-pwm-margin-is-the-user-setting-satpwmswitchmargin-with-default-3-0-amends-adr-305.md |
| ADR-307 | SAT PWM and mode switching follow Alexwijn SAT 5.1.0 for the underheat flame gate, the ignition wait, the flame condition on enable, short-cycle verdicts and a 0.0 return; our rules stay elsewhere (amends ADR-305) | Accepted | 2026-12-06 | - | ADR-307-sat-pwm-and-mode-switching-follow-alexwijn-sat-5-1-0-for-the-underheat-flame-gate-the-ignition-wait-the-flame-condition-on-enable-short-cycle-verdicts-and-a-0-0-return-our-rules-stay-elsewhere-amends-adr-305.md |
| ADR-308 | SAT heating curve self-tune counts a very-low-power hour when the room is more than 0.1 C below target (amends ADR-205) | Accepted | 2026-12-04 | - | ADR-308-sat-heating-curve-self-tune-counts-a-very-low-power-hour-when-the-room-is-more-than-0-1-c-below-target-amends-adr-205.md |
| ADR-309 | flash_esp.py refuses a partial image set instead of detecting the layout, and the telemetry consent text is English in every language pack for the first telemetry beta (amends ADR-298 and ADR-299) | Accepted | 2026-12-03 | - | ADR-309-flash-esp-py-refuses-a-partial-image-set-instead-of-detecting-the-layout-and-the-telemetry-consent-text-is-english-in-every-language-pack-for-the-first-telemetry-beta-amends-adr-298-and-adr-299.md |
| ADR-310 | SAT exposes a read-only 7-day curve advice: one weighted daily mean per local day, median over the last 7 days, in its own small file | Superseded | 2026-12-18 | Superseded by ADR-352 | ADR-310-sat-exposes-a-read-only-7-day-curve-advice-one-weighted-daily-mean-per-local-day-median-over-the-last-7-days-in-its-own-small-file.md |
| ADR-311 | SAT underfloor cold setpoint is 22: a request of exactly 22 idles like 5.1.0 (amends ADR-199) | Accepted | 2026-12-04 | - | ADR-311-sat-underfloor-cold-setpoint-is-22-a-request-of-exactly-22-idles-like-5-1-0-amends-adr-199.md |
| ADR-312 | Accept the blacklist-scrub residual risk for the first remote telemetry beta, with an honest consent text and a whitelist as follow-up (amends ADR-302 decision 3) | Accepted | 2026-12-03 | - | ADR-312-accept-the-blacklist-scrub-residual-risk-for-the-first-remote-telemetry-beta-with-an-honest-consent-text-and-a-whitelist-as-follow-up-amends-adr-302-decision-3.md |
| ADR-313 | The mbedTLS allocator serves every mbedTLS user from PSRAM first on boards with PSRAM (amends ADR-263) | Proposed | 2026-12-02 | - | ADR-313-the-mbedtls-allocator-serves-every-mbedtls-user-from-psram-first-on-boards-with-psram-amends-adr-263.md |
| ADR-315 | One PSRAM ring is the only remote telemetry outage buffer: the uploader and the local download read it (amends ADR-268 and ADR-302) | Accepted | 2026-12-11 | - | ADR-315-one-psram-ring-is-the-only-remote-telemetry-outage-buffer-the-uploader-and-the-local-download-read-it-amends-adr-268-and-adr-302.md |
| ADR-316 | Grow the 4MB app slot to 2368K and shrink LittleFS to 640K, layout safeboot3, one USB migration before the 2.0.0 stable (amends ADR-298 and ADR-191) | Accepted | 2026-12-06 | - | ADR-316-grow-the-4mb-app-slot-to-2368k-and-shrink-littlefs-to-640k-layout-safeboot3-one-usb-migration-before-the-2-0-0-stable-amends-adr-298-and-adr-191.md |
| ADR-317 | A paused or blocked remote telemetry gateway backs off to at most 15 minutes, and the maintainer can stop and resume one gateway (amends ADR-299) | Accepted | 2026-12-03 | - | ADR-317-a-paused-or-blocked-remote-telemetry-gateway-backs-off-to-at-most-15-minutes-and-the-maintainer-can-stop-and-resume-one-gateway-amends-adr-299.md |
| ADR-318 | The web UI may call two named third-party HTTPS services from the user's browser to set the location; the gateway makes no call itself | Accepted | 2026-12-04 | - | ADR-318-the-web-ui-may-call-two-named-third-party-https-services-from-the-user-s-browser-to-set-the-location-the-gateway-makes-no-call-itself.md |
| ADR-319 | SAT heating curve self-tune balances the 12-hour window over four day-parts and sizes its step to the offset, at most 0.2 (amends ADR-260 and ADR-228) | Accepted | 2026-12-03 | - | ADR-319-sat-heating-curve-self-tune-balances-the-12-hour-window-over-four-day-parts-and-sizes-its-step-to-the-offset-at-most-0-2-amends-adr-260-and-adr-228.md |
| ADR-320 | SAT heating curve self-tune stays on ADR-319 (12 counted hours, emptied after a step, step at most 0.2): Sweep v4's 6-hour minimum and shift were measured and not taken | Accepted | 2026-12-04 | - | ADR-320-sat-heating-curve-self-tune-stays-on-adr-319-12-counted-hours-emptied-after-a-step-step-at-most-0-2-sweep-v4-s-6-hour-minimum-and-shift-were-measured-and-not-taken.md |
| ADR-321 | One-click upgrade from GitHub: the browser fetches a release manifest and binaries from GitHub Pages, verifies SHA-256 and feeds the existing /update flow (amends ADR-262) | Accepted | 2026-12-03 | - | ADR-321-one-click-upgrade-from-github-the-browser-fetches-a-release-manifest-and-binaries-from-github-pages-verifies-sha256-and-feeds-the-existing-update-flow-amends-adr-262.md |
| ADR-322 | SAT underfloor cold cutoff has no hysteresis: heating resumes above 22.0 like 5.1.0, radiators keep 0.5 (amends ADR-311) | Accepted | 2026-12-07 | - | ADR-322-sat-underfloor-cold-cutoff-has-no-hysteresis-heating-resumes-above-22-0-like-5-1-0-radiators-keep-0-5-amends-adr-311.md |
| ADR-323 | SAT keeps PWM paused through a full heating-off and resumes it after its off time, like 5.1.0 (amends ADR-305) | Accepted | 2026-12-10 | - | ADR-323-sat-keeps-pwm-paused-through-a-full-heating-off-and-resumes-it-after-its-off-time-like-5-1-0-amends-adr-305.md |
| ADR-324 | SAT removes the Thermal comfort model and its humidity input: setting, REST keys and MQTT topics are retired | Accepted | 2026-12-06 | - | ADR-324-sat-removes-the-thermal-comfort-model-and-its-humidity-input-setting-rest-keys-and-mqtt-topics-are-retired.md |
| ADR-325 | rest_max_inflight reports what the memory rule admits now, and the web UI follows every health answer (amends ADR-300) | Accepted | 2026-12-05 | - | ADR-325-rest-max-inflight-reports-what-the-memory-rule-admits-now-and-the-web-ui-follows-every-health-answer-amends-adr-300.md |
| ADR-326 | The answer to a port 25238 bridge command stays in the remote telemetry recording as a named residual until the debug-text whitelist (amends ADR-302 decision 8 and ADR-312) | Accepted | 2026-12-05 | - | ADR-326-the-answer-to-a-port-25238-bridge-command-stays-in-the-remote-telemetry-recording-as-a-named-residual-until-the-debug-text-whitelist-amends-adr-302-decision-8-and-adr-312.md |
| ADR-327 | Browser geolocation may set the location only on a secure page, rounded to 2 decimals, with no third service and no gateway call (amends ADR-318) | Accepted | 2026-12-06 | - | ADR-327-browser-geolocation-may-set-the-location-only-on-a-secure-page-rounded-to-2-decimals-with-no-third-service-and-no-gateway-call-amends-adr-318.md |
| ADR-328 | Derived dashboard collections and copies of the PocketBase data fall under the 30-day retention and the 7-day deletion, enforced in PocketBase (amends ADR-302) | Accepted | 2026-12-06 | - | ADR-328-derived-dashboard-collections-and-copies-of-the-pocketbase-data-fall-under-the-30-day-retention-and-the-7-day-deletion-enforced-in-pocketbase-amends-adr-302.md |
| ADR-329 | The SAT reference is the latest Alexwijn SAT 5.x release; the pinned thermo-nova 7beaaf5 copy and thermo-nova-spec.md are historical only (amends ADR-292) | Accepted | 2026-12-07 | - | ADR-329-the-sat-reference-is-the-latest-alexwijn-sat-5-x-release-the-pinned-thermo-nova-7beaaf5-copy-and-thermo-nova-spec-md-are-historical-only-amends-adr-292.md |
| ADR-330 | Under a starved heap the WiFi supervisor counts app-level progress: a REST request with no completed response in 120 s counts as dead even when the gateway answers ping; a quiet unit is never affected (amends ADR-258 and ADR-261) | Accepted | 2026-12-25 | - | ADR-330-under-a-starved-heap-the-wifi-supervisor-counts-app-level-progress-a-rest-request-with-no-completed-response-in-120-s-counts-as-dead-even-when-the-gateway-answers-ping-a-quiet-unit-is-never-affected-amends-adr-258-and-adr-261.md |
| ADR-331 | The 7-day curve advice is reset by its own command, sat/advice_reset on MQTT and POST /api/v2/sat/advice_reset, which clears the RAM ring and /sat_advice7d.json together on the loop task (amends ADR-310) | Superseded | 2026-12-18 | Superseded by ADR-352 | ADR-331-the-7-day-curve-advice-is-reset-by-its-own-command-sat-advice-reset-on-mqtt-and-post-api-v2-sat-advice-reset-which-clears-the-ram-ring-and-sat-advice7d-json-together-on-the-loop-task-amends-adr-310.md |
| ADR-332 | SAT minimum start setpoint: a user setting, default 22, floors the CS only until the flame lights; the PWM off phase, cold cutoff and hot water keep their values (amends ADR-199) | Accepted | 2026-12-16 | - | ADR-332-sat-minimum-start-setpoint-a-user-setting-default-22-floors-the-cs-only-until-the-flame-lights-pwm-off-cold-cutoff-and-hot-water-keep-their-values-amends-adr-199.md |
| ADR-333 | SAT hands control back to the thermostat when the flow temperature (ID25) is Data-Invalid or older than 60 s, and resumes in the mode it had before (replaces the keep-control flow-missing rule of entries 218 and 241) | Accepted | 2026-12-11 | - | ADR-333-sat-hands-control-back-to-the-thermostat-when-the-flow-temperature-id25-is-data-invalid-or-older-than-60-s-and-resumes-in-the-mode-it-had-before-replaces-the-keep-control-flow-missing-rule-of-entries-218-and-241.md |
| ADR-334 | The frost guard also acts during a SAT hand-back when no thermostat is on the bus (amends ADR-294) | Accepted | 2026-12-10 | - | ADR-334-the-frost-guard-also-acts-during-a-sat-hand-back-when-no-thermostat-is-on-the-bus-amends-adr-294.md |
| ADR-335 | An OTGW32 without stored WiFi tries Ethernet before the WiFi setup portal (amends ADR-127) | Accepted | 2026-12-18 | - | ADR-335-an-otgw32-without-stored-wifi-tries-ethernet-before-the-wifi-setup-portal-amends-adr-127.md |
| ADR-336 | The location becomes a general setting asked in onboarding and required for remote telemetry, with unchanged telemetry wire names (amends ADR-318 and ADR-299) | Accepted | 2026-12-10 | - | ADR-336-the-location-becomes-a-general-setting-asked-in-onboarding-and-required-for-remote-telemetry-with-unchanged-telemetry-wire-names-amends-adr-318-and-adr-299.md |
| ADR-337 | The remote telemetry device record carries the location at 0.1 degree and every location change reaches it (amends ADR-302 and ADR-318) | Accepted | 2026-12-10 | - | ADR-337-the-remote-telemetry-device-record-carries-the-location-at-0-1-degree-and-every-location-change-reaches-it-amends-adr-302-and-adr-318.md |
| ADR-338 | SAT continues a paused PWM after an outside-temperature or flow hand-back instead of starting in continuous (amends ADR-305) | Accepted | 2026-12-11 | - | ADR-338-sat-continues-a-paused-pwm-after-an-outside-temperature-or-flow-hand-back-instead-of-starting-in-continuous-amends-adr-305.md |
| ADR-340 | The 5.1.0 curve advice as built: about 630 B of RAM, a v2 file of closed days written on change, a reset that keeps the coefficient settle, and log and MQTT rules (amends ADR-310 and ADR-331) | Rejected | 2026-12-16 | - | ADR-340-the-5-1-0-curve-advice-as-built-about-630-b-of-ram-a-v2-file-of-closed-days-written-on-change-a-reset-that-keeps-the-coefficient-settle-and-log-and-mqtt-rules-amends-adr-310-and-adr-331.md |
| ADR-341 | The GitHub update source offers a web-files-only repair of the running release when the web files do not match the firmware (amends ADR-321 item 4) | Accepted | 2026-12-11 | - | ADR-341-the-github-update-source-offers-a-web-files-only-repair-of-the-running-release-when-the-web-files-do-not-match-the-firmware-amends-adr-321-item-4.md |
| ADR-342 | delete-day and delete-all leave dash_aggregates to its 2-day expiry instead of emptying it in the delete transaction (amends ADR-328 point 1) | Rejected | 2026-12-18 | - | ADR-342-delete-day-and-delete-all-leave-dash-aggregates-to-its-2-day-expiry-instead-of-emptying-it-in-the-delete-transaction-amends-adr-328-point-1.md |
| ADR-343 | SAT tolerance band: a heat pump's CH burn runs 600 s before a band stop (amends ADR-250 and ADR-253) | Accepted | 2026-12-17 | - | ADR-343-sat-tolerance-band-a-heat-pump-s-ch-burn-runs-600-s-before-a-band-stop-amends-adr-250-and-adr-253.md |
| ADR-344 | A boiler fault ends a SAT hand-back, and the frost guard stays off during the fault stop (amends ADR-333 and ADR-334) | Accepted | 2026-12-12 | - | ADR-344-a-boiler-fault-ends-a-sat-hand-back-and-the-frost-guard-stays-off-during-the-fault-stop-amends-adr-333-and-adr-334.md |
| ADR-345 | The location is stored in settings.ini at 4 decimals, about 11 m, so every recorded copy rounds to the same 0.1-degree cell (amends ADR-336 and ADR-318) | Accepted | 2026-12-18 | - | ADR-345-the-location-is-stored-in-settings-ini-at-4-decimals-about-11-m-so-every-recorded-copy-rounds-to-the-same-0-1-degree-cell-amends-adr-336-and-adr-318.md |
| ADR-346 | While the location opt-out is set, every place write is ignored on every path, and only an explicit ui_locationoptout=false ends it (amends ADR-336 and ADR-318) | Accepted | 2026-12-18 | - | ADR-346-while-the-location-opt-out-is-set-every-place-write-is-ignored-on-every-path-and-only-an-explicit-ui-locationoptout-false-ends-it-amends-adr-336-and-adr-318.md |
| ADR-347 | A boiler fault is a fourth full heating-off: the fault stop pauses PWM and sends the configured maximum modulation (amends ADR-323) | Accepted | 2026-12-12 | - | ADR-347-a-boiler-fault-is-a-fourth-full-heating-off-the-fault-stop-pauses-pwm-and-sends-the-configured-maximum-modulation-amends-adr-323.md |
| ADR-350 | SAT cold cutoff of a heat pump waits for 600 s of burn and of a hybrid for 180 s, a gas boiler keeps acting at once (amends ADR-305 decision 8) | Accepted | 2026-12-19 | - | ADR-350-sat-cold-cutoff-of-a-heat-pump-waits-for-600-s-of-burn-every-other-source-keeps-acting-at-once-amends-adr-305-decision-8.md |
| ADR-352 | SAT ships no 7-day curve advice: the advice of ADR-310 and the reset command of ADR-331 are removed (supersedes ADR-310 and ADR-331) | Accepted | 2026-12-18 | Supersedes ADR-310, ADR-331 | ADR-352-sat-ships-no-7-day-curve-advice-the-advice-of-adr-310-and-the-reset-command-of-adr-331-are-removed-supersedes-adr-310-and-adr-331.md |
| ADR-353 | Remote telemetry upload retries with backoff up to half of the buffer time, per-unit random jitter, a spread after recovery and a rate-limited catch-up (amends ADR-317) | Accepted | 2026-12-17 | - | ADR-353-remote-telemetry-upload-retries-with-backoff-up-to-half-of-the-buffer-time-per-unit-random-jitter-a-spread-after-recovery-and-a-rate-limited-catch-up-amends-adr-317.md |
| ADR-354 | OT engine runs in its own FreeRTOS task above loop and async_tcp, woken by the OpenTherm interrupts | Proposed | 2026-12-18 | - | ADR-354-ot-engine-runs-in-its-own-freertos-task-above-loop-and-async-tcp-woken-by-the-opentherm-interrupts.md |
| ADR-355 | OpenTherm TX frames are generated by the RMT peripheral on the ESP32-S3 instead of per-edge timer interrupts | Accepted | 2026-12-18 | - | ADR-355-opentherm-tx-frames-are-generated-by-the-rmt-peripheral-on-the-esp32-s3-instead-of-per-edge-timer-interrupts.md |
| ADR-356 | An OpenTherm stall hands the bus to the thermostat through the OTGW32 bypass relay | Proposed | 2026-12-18 | - | ADR-356-an-opentherm-stall-hands-the-bus-to-the-thermostat-through-the-otgw32-bypass-relay.md |
| ADR-357 | Combo board: DIYLESS OpenTherm shields on a LOLIN S3 Mini as a selectable OT-Direct board profile (amends ADR-127, ADR-158 and ADR-201) | Accepted | 2026-12-17 | - | ADR-357-combo-board-diyless-opentherm-shields-on-a-lolin-s3-mini-as-a-selectable-ot-direct-board-profile-amends-adr-127-adr-158-and-adr-201.md |
| ADR-358 | OT-Direct discovery mode probes the boiler's Data-IDs in thermostat slots, remembers the answers and polls what the thermostat never asks | Accepted | 2026-12-18 | - | ADR-358-ot-direct-discovery-mode-probes-the-boiler-s-data-ids-in-thermostat-slots-remembers-the-answers-and-polls-what-the-thermostat-never-asks.md |
| ADR-359 | SAT floors the no-return start-up window before the flame like the other pre-flame paths (amends ADR-332 and entry 263) | Accepted | 2026-12-18 | - | ADR-359-sat-floors-the-no-return-start-up-window-before-the-flame-like-the-other-pre-flame-paths-amends-adr-332-and-entry-263.md |
| ADR-360 | In OT-Direct master mode a TT= or TC= override is answer state while a thermostat is served and a write to the boiler when none is (amends ADR-223) | Accepted | 2026-12-25 | - | ADR-360-in-ot-direct-master-mode-a-tt-or-tc-override-is-answer-state-while-a-thermostat-is-served-and-a-write-to-the-boiler-when-none-is-amends-adr-223.md |
| ADR-361 | The web UI fonts load from the OTGW site, with the system fonts as fallback (amends ADR-318 and ADR-362) | Accepted | 2026-12-18 | - | ADR-361-the-web-ui-fonts-load-from-the-otgw-site-with-the-system-fonts-as-fallback-amends-adr-318-and-adr-362.md |
| ADR-362 | Language packs that do not fit on LittleFS are fetched by the browser from GitHub Pages, after the user chooses them (amends ADR-219 and ADR-318) | Accepted | 2026-12-18 | - | ADR-362-language-packs-that-do-not-fit-on-littlefs-are-fetched-by-the-browser-from-github-pages-after-the-user-chooses-them-amends-adr-219-and-adr-318.md |
| ADR-363 | An OTGW32 tries wired Ethernet first at every boot with a 5 s wire-loss fallback to WiFi (amends ADR-335 and ADR-127) | Accepted | 2026-12-21 | - | ADR-363-an-otgw32-tries-wired-ethernet-first-at-every-boot-with-a-5-s-wire-loss-fallback-to-wifi-amends-adr-335-and-adr-127.md |
| ADR-364 | An Ethernet link that stays up but passes no traffic is detected by the gateway probe and its witnesses and recovered in rising steps (amends ADR-258, ADR-261, ADR-330 and ADR-363) | Accepted | 2026-12-25 | - | ADR-364-an-ethernet-link-that-stays-up-but-passes-no-traffic-is-detected-by-the-gateway-probe-and-its-witnesses-and-recovered-in-rising-steps-amends-adr-258-adr-261-adr-330-and-adr-363.md |
| ADR-365 | The BLE scanner starts only when it is used (amends ADR-257) | Accepted | 2026-12-23 | - | ADR-365-the-ble-scanner-starts-only-when-it-is-used-amends-adr-257.md |
| ADR-366 | A board in OT-Direct mode gets no PIC serial task and no PIC queues (amends ADR-130) | Accepted | 2026-12-23 | - | ADR-366-a-board-in-ot-direct-mode-gets-no-pic-serial-task-and-no-pic-queues-amends-adr-130.md |
| ADR-367 | What remote telemetry still records of a port 25238 command on OT-Direct is accepted, and the run on a unit moves after the first stable 2.x (amends ADR-302 decision 8 and ADR-312) | Accepted | 2026-12-23 | - | ADR-367-what-remote-telemetry-still-records-of-a-port-25238-command-on-ot-direct-is-accepted-and-the-run-on-a-unit-moves-after-the-first-stable-2-x-amends-adr-302-decision-8-and-adr-312.md |
| ADR-368 | Boards without PSRAM refuse an MQTT publish on total free heap instead of on the largest free block (amends ADR-167) | Accepted | 2026-12-23 | - | ADR-368-boards-without-psram-refuse-an-mqtt-publish-on-total-free-heap-instead-of-on-the-largest-free-block-amends-adr-167.md |
| ADR-369 | An OTGW32 waits up to 5 s for the cable at boot and leaves Ethernet off while the boot-loop guard is closed (amends ADR-363 and ADR-335) | Accepted | 2026-12-22 | - | ADR-369-an-otgw32-waits-up-to-5-s-for-the-cable-at-boot-and-leaves-ethernet-off-while-the-boot-loop-guard-is-closed-amends-adr-363-and-adr-335.md |
| ADR-370 | A DIYLESS board gets no software restart and no web update until the cause of its restart hang is known (amends ADR-357) | Accepted | 2026-12-22 | - | ADR-370-a-diyless-board-gets-no-software-restart-and-no-web-update-until-the-cause-of-its-restart-hang-is-known-amends-adr-357.md |
| ADR-371 | SAT continues a paused PWM after an OpenTherm loss as after the other two hand-backs (amends ADR-338) | Accepted | 2026-12-22 | - | ADR-371-sat-continues-a-paused-pwm-after-an-opentherm-loss-as-after-the-other-two-hand-backs-amends-adr-338.md |
| ADR-372 | A silent or unconfigured W5500 is reset and set up again in place before WiFi or a gateway restart (amends ADR-364 and ADR-363) | Accepted | 2026-12-23 | - | ADR-372-a-silent-or-unconfigured-w5500-is-reset-and-set-up-again-in-place-before-wifi-or-a-gateway-restart-amends-adr-364.md |
| ADR-373 | Link with a generated copy of the linker script and give unused BLE code memory to the heap on boards without PSRAM | Accepted | 2026-12-23 | - | ADR-373-link-with-a-generated-copy-of-the-linker-script-and-give-unused-ble-code-memory-to-the-heap-on-boards-without-psram.md |
| ADR-374 | A user setting decides how SAT continues after a stop, in PWM or in continuous (amends ADR-323, ADR-338, ADR-347 and ADR-371) | Accepted | 2026-12-23 | - | ADR-374-a-user-setting-decides-how-sat-continues-after-a-stop-in-pwm-or-in-continuous-amends-adr-323-adr-338-adr-347-and-adr-371.md |
| ADR-376 | OT-Direct switches from master mode to gateway mode at the first valid thermostat frame (amends ADR-066, supersedes ADR-241) | Accepted | 2026-12-23 | Supersedes ADR-241 | ADR-376-ot-direct-switches-from-master-mode-to-gateway-mode-at-the-first-valid-thermostat-frame-amends-adr-066-supersedes-adr-241.md |
| ADR-378 | OT-Direct as master sends about one frame per second, in fair turns with longer intervals (amends ADR-068) | Accepted | 2026-12-25 | - | ADR-378-ot-direct-as-master-sends-about-one-frame-per-second-in-fair-turns-with-longer-intervals-amends-adr-068.md |
| ADR-379 | The frost guard also acts while a connected thermostat asks for no heat (amends ADR-294 and ADR-334) | Accepted | 2026-12-23 | - | ADR-379-the-frost-guard-also-acts-while-a-connected-thermostat-asks-for-no-heat-amends-adr-294-and-adr-334.md |
| ADR-380 | While SAT is enabled it refuses every outside heating command, hot water stays free (amends ADR-179) | Accepted | 2026-12-23 | - | ADR-380-while-sat-is-enabled-it-refuses-every-outside-heating-command-hot-water-stays-free-amends-adr-179.md |
| ADR-381 | The frost guard also acts while SAT is in control and asks for no heat (amends ADR-379) | Accepted | 2026-12-23 | - | ADR-381-the-frost-guard-also-acts-while-sat-is-in-control-and-asks-for-no-heat-amends-adr-379.md |
| ADR-382 | The W5500 is also reset when a cable has a link but no address while WiFi is in use, and a low heap no longer stops the check of the wire (amends ADR-372) | Accepted | 2026-12-23 | - | ADR-382-the-w5500-is-also-reset-when-a-cable-has-a-link-but-no-address-while-wifi-is-in-use-and-a-low-heap-no-longer-stops-the-check-of-the-wire-amends-adr-372.md |
| ADR-383 | OT-Direct gateway mode also reads the flow temperature in a supported thermostat slot while SAT is on (amends ADR-224) | Accepted | 2026-12-23 | - | ADR-383-ot-direct-gateway-mode-also-reads-the-flow-temperature-in-a-supported-thermostat-slot-while-sat-is-on-amends-adr-224.md |
| ADR-384 | The repeat time of the SAT values on MQTT is kept in 16 bits (amends ADR-111) | Accepted | 2026-12-24 | - | ADR-384-the-repeat-time-of-the-sat-values-on-mqtt-is-kept-in-16-bits-amends-adr-111.md |
| ADR-385 | The first stable 2.x may ship without the telemetry whitelist, and the whitelist has no fixed release (amends ADR-312) | Accepted | 2026-12-24 | - | ADR-385-the-first-stable-2-x-may-ship-without-the-telemetry-whitelist-and-the-whitelist-has-no-fixed-release-amends-adr-312.md |
| ADR-386 | Only a device on the setup portal holds back the restart that repairs a dead cable connection (amends ADR-382) | Accepted | 2026-12-24 | - | ADR-386-only-a-device-on-the-setup-portal-holds-back-the-restart-that-repairs-a-dead-cable-connection-amends-adr-382.md |
| ADR-387 | Unused parts of libraries are left out of the image with small stubs or checked patches | Accepted | 2026-12-24 | - | ADR-387-unused-parts-of-libraries-are-left-out-of-the-image-with-small-stubs-or-checked-patches.md |
| ADR-388 | The BLE library is built without pairing and with the smallest write queue (amends ADR-185) | Accepted | 2026-12-24 | - | ADR-388-the-ble-library-is-built-without-pairing-and-with-the-smallest-write-queue-amends-adr-185.md |
| ADR-389 | The image leaves out the error lines of the Arduino core and prints its own board lines directly (amends ADR-127, ADR-158 and ADR-201) | Accepted | 2026-12-24 | - | ADR-389-the-image-leaves-out-the-error-lines-of-the-arduino-core-and-prints-its-own-board-lines-directly-amends-adr-127-adr-158-and-adr-201.md |
| ADR-390 | Every build compares the size of the image with a recorded size, and growth needs a reason | Accepted | 2026-12-24 | - | ADR-390-every-build-compares-the-size-of-the-image-with-the-last-one-and-growth-needs-a-reason.md |
| ADR-391 | OpenTherm lines wait in a 2 KB ring instead of 16 slots of 520 bytes (amends ADR-129) | Accepted | 2026-12-24 | - | ADR-391-opentherm-lines-wait-in-a-2-kb-ring-instead-of-16-slots-of-520-bytes-amends-adr-129.md |
| ADR-392 | The ring buffer code runs from flash and unused flash chip drivers are left out by linker options | Accepted | 2026-12-24 | - | ADR-392-the-ring-buffer-code-runs-from-flash-and-unused-flash-chip-drivers-are-left-out-by-linker-options.md |
| ADR-393 | A failed nothrow allocation really returns null, and the web server then refuses the connection | Accepted | 2026-12-24 | - | ADR-393-a-failed-nothrow-allocation-really-returns-null-and-the-web-server-then-refuses-the-connection.md |
| ADR-394 | A new request on a port that was just closed opens at once instead of waiting two minutes | Accepted | 2026-12-24 | - | ADR-394-a-new-request-on-a-port-that-was-just-closed-opens-at-once-instead-of-waiting-two-minutes.md |
| ADR-395 | A search for Bluetooth sensors starts only with 72,000 B of free memory (amends ADR-365) | Accepted | 2026-12-24 | - | ADR-395-a-search-for-bluetooth-sensors-starts-only-with-72-000-b-of-free-memory-amends-adr-365.md |
| ADR-396 | The solar surplus has its own time limit and an external room temperature is valid for 5 minutes (amends ADR-110) | Accepted | 2026-12-24 | - | ADR-396-the-solar-surplus-has-its-own-time-limit-and-an-external-room-temperature-is-valid-for-5-minutes-amends-adr-110.md |
| ADR-397 | Three repairs in AsyncTCP so a connection is always cleaned up (amends ADR-232 and ADR-393) | Accepted | 2026-12-24 | - | ADR-397-three-repairs-in-asynctcp-so-a-connection-is-always-cleaned-up-amends-adr-232-and-adr-393.md |
| ADR-398 | The page gets the room temperature of the frost guard, and a user CS= below 8 is answered within 5 seconds (amends ADR-379) | Accepted | 2026-12-24 | - | ADR-398-the-page-gets-the-room-temperature-of-the-frost-guard-and-a-user-cs-below-8-is-answered-within-5-seconds-amends-adr-379.md |
| ADR-399 | On the cable, a gateway without memory that answers no web request restarts after 8 checks (amends ADR-364 and ADR-330) | Accepted | 2026-12-25 | - | ADR-399-on-the-cable-a-gateway-without-memory-that-answers-no-web-request-restarts-after-8-checks-amends-adr-364-and-adr-330.md |
| ADR-400 | A cable that is back without an address gets one restart before the emergency network opens (amends ADR-363, ADR-372 and ADR-382) | Accepted | 2026-12-24 | - | ADR-400-a-cable-that-is-back-without-an-address-gets-one-restart-before-the-emergency-network-opens-amends-adr-363-adr-372-and-adr-382.md |
| ADR-401 | The web page registers a gateway at the collection point once and after every firmware change, on unless the user switches it off (amends ADR-302, ADR-318, ADR-337 and ADR-362) | Accepted | 2026-12-25 | - | ADR-401-the-web-page-registers-a-gateway-at-the-collection-point-once-and-after-every-firmware-change-on-unless-the-user-switches-it-off-amends-adr-302-adr-318-adr-337-and-adr-362.md |
| ADR-402 | Our own copy of the W5500 driver of ESP-IDF, so one wrong frame length cannot stop reception on the cable | Accepted | 2026-12-25 | - | ADR-402-our-own-copy-of-the-w5500-driver-of-esp-idf-so-one-wrong-frame-length-cannot-stop-reception-on-the-cable.md |
| ADR-403 | A dead web page restarts the gateway only when MQTT cannot send either (amends ADR-330 and ADR-399) | Accepted | 2026-12-25 | - | ADR-403-a-dead-web-page-restarts-the-gateway-only-when-mqtt-cannot-send-either-amends-adr-330-and-adr-399.md |
| ADR-404 | A cable that is put back after it was judged dead also gets the restart before the emergency network (amends ADR-400) | Accepted | 2026-12-25 | - | ADR-404-a-cable-that-is-put-back-after-it-was-judged-dead-also-gets-the-restart-before-the-emergency-network-amends-adr-400.md |
| ADR-405 | The browser keeps the graph history per gateway in IndexedDB, 24 hours fine and 7 days at the step of the gateway (amends ADR-193 and ADR-245) | Accepted | 2026-12-25 | - | ADR-405-the-browser-keeps-the-graph-history-per-gateway-in-indexeddb-24-hours-fine-and-7-days-at-the-step-of-the-gateway-amends-adr-193-and-adr-245.md |
| ADR-406 | The body of a web request is kept with that request on the heap, at most 2560 bytes (amends ADR-053 and ADR-132) | Accepted | 2026-12-25 | - | ADR-406-the-body-of-a-web-request-is-kept-with-that-request-on-the-heap-at-most-2560-bytes-amends-adr-053-and-adr-132.md |
| ADR-407 | The web page tries a failed registration again every 5 minutes while it is open (amends ADR-401) | Accepted | 2026-12-25 | - | ADR-407-the-web-page-tries-a-failed-registration-again-every-5-minutes-while-it-is-open-amends-adr-401.md |
| ADR-408 | SAT gains, rounding and the restore of the PID state as decided since ADR-197 (amends ADR-197 and ADR-198) | Accepted | 2026-12-25 | - | ADR-408-sat-gains-rounding-and-the-restore-of-the-pid-state-as-decided-since-adr-197-amends-adr-197-and-adr-198.md |
| ADR-409 | The 5 minute count from PWM to continuous does not run in a SAT tolerance band pause (amends ADR-250) | Accepted | 2026-12-25 | - | ADR-409-the-5-minute-count-from-pwm-to-continuous-does-not-run-in-a-sat-tolerance-band-pause-amends-adr-250.md |
| ADR-410 | The own status frame of OT-Direct follows the same rule for its bits as the relayed one (amends ADR-229) | Accepted | 2026-12-26 | - | ADR-410-the-own-status-frame-of-ot-direct-follows-the-same-rule-for-its-bits-as-the-relayed-one-amends-adr-229.md |
| ADR-411 | The body of a web request is kept only when 4096 bytes in one block stay free (amends ADR-406) | Accepted | 2026-12-26 | - | ADR-411-the-body-of-a-web-request-is-kept-only-when-4096-bytes-in-one-block-stay-free-amends-adr-406.md |
| ADR-412 | The self-tune does not count the hours in which the room settles after a target change (amends ADR-234) | Accepted | 2026-12-26 | - | ADR-412-the-self-tune-does-not-count-the-hours-in-which-the-room-settles-after-a-target-change-amends-adr-234.md |
| ADR-413 | While SAT is on it also refuses the MQTT room setpoint of the OTGW32 and clears an old one when it is switched on (amends ADR-380) | Accepted | 2026-12-26 | - | ADR-413-while-sat-is-on-it-also-refuses-the-mqtt-room-setpoint-of-the-otgw32-and-clears-an-old-one-when-it-is-switched-on-amends-adr-380.md |
| ADR-414 | The location dialog also proposes the time zone and the gateway keeps the one the user chose (amends ADR-318) | Accepted | 2026-12-26 | - | ADR-414-the-location-dialog-also-proposes-the-time-zone-and-the-gateway-keeps-the-one-the-user-chose-amends-adr-318.md |
| ADR-415 | A failed registration is tried again with growing waits, and the browser remembers an accepted one (amends ADR-407) | Accepted | 2026-12-26 | - | ADR-415-a-failed-registration-is-tried-again-with-growing-waits-and-the-browser-remembers-an-accepted-one-amends-adr-407.md |
| ADR-416 | The MQTT topics for pump control and remote water filling say ON when the boiler supports it, and supports_remote_reset is renamed (amends ADR-106) | Accepted | 2026-12-26 | - | ADR-416-the-mqtt-topics-for-pump-control-and-remote-water-filling-say-on-when-the-boiler-supports-it-and-supports-remote-reset-is-renamed-amends-adr-106.md |
| ADR-417 | A task of its own moves telemetry records from staging into the ring, and a slot is freed only when its record is stored (amends ADR-315) | Accepted | 2026-12-26 | - | ADR-417-a-task-of-its-own-moves-telemetry-records-from-staging-into-the-ring-and-a-slot-is-freed-only-when-its-record-is-stored-amends-adr-315.md |
| ADR-418 | A telemetry record is ticked off only on proof of storage, and is dropped only after three refusals with 5 and 10 minutes in between (amends ADR-315 and ADR-353) | Accepted | 2026-12-26 | - | ADR-418-a-telemetry-record-is-ticked-off-only-on-proof-of-storage-and-is-dropped-only-after-three-refusals-with-5-and-10-minutes-in-between-amends-adr-315-and-adr-353.md |
| ADR-419 | No wait of the remote telemetry upload is longer than 10 minutes (amends ADR-353 and ADR-317) | Accepted | 2026-12-26 | - | ADR-419-no-wait-of-the-remote-telemetry-upload-is-longer-than-10-minutes-amends-adr-353-and-adr-317.md |
| ADR-420 | The small graph ring comes from the internal heap at boot, only when there is no PSRAM ring (amends ADR-193 and ADR-053) | Accepted | 2026-12-26 | - | ADR-420-the-small-graph-ring-comes-from-the-internal-heap-at-boot-only-when-there-is-no-psram-ring-amends-adr-193-and-adr-053.md |
| ADR-421 | The line buffer of the OpenTherm replay lives on the heap only while a replay runs (amends ADR-247 and ADR-053) | Accepted | 2026-12-26 | - | ADR-421-the-line-buffer-of-the-opentherm-replay-lives-on-the-heap-only-while-a-replay-runs-amends-adr-247-and-adr-053.md |
| ADR-422 | The gateway's own read of the flow temperature waits 45 s for the thermostat, tries again after 10 s and stops after three Unknown-DataID answers (amends ADR-383 and ADR-224) | Accepted | 2026-12-27 | - | ADR-422-the-gateway-s-own-read-of-the-flow-temperature-waits-45-s-for-the-thermostat-tries-again-after-10-s-and-stops-after-three-unknown-dataid-answers-amends-adr-383-and-adr-224.md |
| ADR-423 | The frost guard also acts after a safety stop of SAT (amends ADR-334) | Accepted | 2026-12-26 | - | ADR-423-the-frost-guard-also-acts-after-a-safety-stop-of-sat-amends-adr-334.md |
| ADR-424 | FreeRTOS functions that no interrupt uses run from flash (extends ADR-373) | Deprecated | 2026-12-28 | - | ADR-424-freertos-functions-that-no-interrupt-uses-run-from-flash-extends-adr-373.md |
| ADR-425 | The tables of the connection measurement live on the heap only while it measures (amends ADR-053) | Accepted | 2026-12-27 | - | ADR-425-the-tables-of-the-connection-measurement-live-on-the-heap-only-while-it-measures-amends-adr-053.md |
| ADR-426 | The code of malloc and free runs from flash while the firmware only scans over Bluetooth (extends ADR-373) | Deprecated | 2026-12-27 | - | ADR-426-the-code-of-malloc-and-free-runs-from-flash-while-the-firmware-only-scans-over-bluetooth-extends-adr-373.md |
| ADR-428 | Without an own choice the web page follows the browser language, also for a pack from GitHub Pages, and an own choice is always kept (amends ADR-362) | Accepted | 2026-12-27 | - | ADR-428-without-an-own-choice-the-web-page-follows-the-browser-language-also-for-a-pack-from-github-pages-and-an-own-choice-is-always-kept-amends-adr-362.md |
| ADR-429 | A gateway with remote telemetry on is always registered by the browser, and the registration goes first (amends ADR-401) | Accepted | 2026-12-27 | - | ADR-429-a-gateway-with-remote-telemetry-on-is-always-registered-by-the-browser-and-the-registration-goes-first-amends-adr-401.md |
| ADR-430 | The names of the Dallas sensors stay in their own file, dallas_labels.ini, not in the settings file (amends ADR-020 and ADR-033) | Accepted | 2026-12-30 | - | ADR-430-the-names-of-the-dallas-sensors-stay-in-their-own-file-dallas-labels-ini-not-in-the-settings-file-amends-adr-020-and-adr-033.md |
| ADR-431 | The registration dialog opens by itself until the user has pressed yes or no on that gateway, and nothing is sent before a yes (amends ADR-401) | Accepted | 2026-12-30 | - | ADR-431-the-registration-dialog-opens-by-itself-until-the-user-has-pressed-yes-or-no-on-that-gateway-and-nothing-is-sent-before-a-yes-amends-adr-401.md |
| ADR-432 | OpenTherm interrupt code that gains nothing from IRAM runs from flash (amends ADR-355) | Accepted | 2026-12-30 | - | ADR-432-opentherm-interrupt-code-that-gains-nothing-from-iram-runs-from-flash-amends-adr-355.md |
| ADR-433 | A PWM pause of SAT sends CH=0 with the calculated setpoint on a PIC gateway where the setpoint did not reach the boiler (amends ADR-199 and ADR-332) | Accepted | 2026-12-30 | - | ADR-433-a-pwm-pause-of-sat-sends-ch-0-with-the-calculated-setpoint-on-a-pic-gateway-where-the-setpoint-did-not-reach-the-boiler-amends-adr-199-and-adr-332.md |
| ADR-434 | The self-tune does not count ticks without heat demand while the room is more than 0.3 C too warm (amends ADR-231) | Accepted | 2026-12-30 | - | ADR-434-the-self-tune-does-not-count-ticks-without-heat-demand-while-the-room-is-more-than-0-3-c-too-warm-amends-adr-231.md |
| ADR-435 | SAT gets its own thermostat card in Home Assistant next to the existing one (amends ADR-248) | Accepted | 2026-12-30 | - | ADR-435-sat-gets-its-own-thermostat-card-in-home-assistant-next-to-the-existing-one-amends-adr-248.md |
| ADR-436 | All language packs come from GitHub Pages and none is on the gateway any more (amends ADR-362, ADR-219 and ADR-428) | Accepted | 2026-12-30 | - | ADR-436-all-language-packs-come-from-github-pages-and-none-is-on-the-gateway-any-more-amends-adr-362-adr-219-and-adr-428.md |
| ADR-437 | Every registration has a removal date: 1 February 2027 for those from before 2.0.2, and 24 months after the report for the others (amends ADR-401 and ADR-431) | Accepted | 2026-12-30 | - | ADR-437-every-registration-has-a-removal-date-1-february-2027-for-those-from-before-2-0-2-and-24-months-after-the-report-for-the-others-amends-adr-401-and-adr-431.md |
| ADR-438 | The list of overrides always holds the value that the gateway put in (amends ADR-118) | Accepted | 2026-12-30 | - | ADR-438-the-list-of-overrides-always-holds-the-value-that-the-gateway-put-in-amends-adr-118.md |
| ADR-439 | SAT stops when an outside controller no longer confirms it, if the user asks for that | Accepted | 2026-12-31 | - | ADR-439-sat-stops-when-an-outside-controller-no-longer-confirms-it-if-the-user-asks-for-that.md |
| ADR-440 | OT-Direct reads the boiler identity outside its poll table and shows brand, version and serial number as text (amends ADR-224, ADR-302, ADR-358, ADR-378, ADR-383 and ADR-422) | Accepted | 2027-01-02 | - | ADR-440-ot-direct-reads-the-boiler-identity-outside-its-poll-table-and-shows-brand-version-and-serial-number-as-text-amends-adr-224-adr-302-adr-358-adr-378-adr-383-and-adr-422.md |
| ADR-441 | Graph history stores the raw signed modulation (-100..126), with -128 meaning no value (amends ADR-193) | Accepted | 2027-01-02 | - | ADR-441-graph-history-stores-the-raw-signed-modulation-with-128-meaning-no-value-amends-adr-193.md |
| ADR-442 | The registration also takes the boiler and thermostat that the user fills in and sends (amends ADR-401, ADR-415 and ADR-431) | Accepted | 2027-01-02 | - | ADR-442-the-registration-also-takes-the-boiler-and-thermostat-that-the-user-fills-in-and-sends-amends-adr-401-adr-415-and-adr-431.md |
| ADR-443 | The registration also takes the measured codes of boiler and thermostat when the user presses Send (amends ADR-401, ADR-431 and ADR-442) | Proposed | 2027-01-02 | - | ADR-443-the-registration-also-takes-the-measured-codes-of-boiler-and-thermostat-when-the-user-presses-send-amends-adr-401-adr-431-and-adr-442.md |
<!-- adr-kit-index:end -->
