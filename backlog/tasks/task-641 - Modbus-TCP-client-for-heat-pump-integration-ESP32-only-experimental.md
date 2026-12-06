---
id: TASK-641
title: Modbus TCP client for heat pump integration (ESP32-only, experimental)
status: To Do
assignee:
  - '@claude'
created_date: '2026-05-20T18:31:00Z'
updated_date: '2026-12-06T22:58:11Z'
labels:
  - parked
milestone: 2.1.0
dependencies:
  - TASK-640
priority: low
ordinal: 44000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
OTGW-firmware is OpenTherm-centric by design, and that scope is deliberate. However, the heat pump market is moving to Modbus as the primary control and telemetry protocol, while OpenTherm coverage for heat pumps remains thin. This task adds a minimal, optional, ESP32-only Modbus TCP client that polls a configurable register map from a heat pump on the local network. The client publishes register values to MQTT (with HA auto-discovery) and exposes a small write surface for setpoint changes. RTU/RS485 is deliberately out of scope for this iteration: it requires hardware (MAX485 transceiver, wiring) and substantially expands testing surface. TCP-only keeps the scope to "another network client", same as MQTT or NTP.

The feature is positioned as experimental and opt-in:
- Disabled by default
- ESP32 only (compile-time excluded on ESP8266 due to memory pressure)
- Vendor-agnostic: users supply their own register map via a JSON config file on LittleFS
- No vendor-specific code in firmware; vendor profiles live as community-contributed JSON files in docs/features/modbus-profiles/
- Polling read + small write surface only; no flow control, no master mode, no scan/discovery

The strategic intent is to acknowledge the heat-pump direction without committing to heat-pump-first redesign. OpenTherm remains the primary control path. Modbus is a side channel for telemetry and limited write access on systems where OpenTherm coverage is insufficient.

This task does NOT wire Modbus into SAT's control loop. SAT continues to operate purely on OpenTherm and external sensor inputs. A future task may introduce Modbus-derived inputs into SAT, but that decision is deferred until this base feature is mature.

Pairs with TASK-640 (PV-surplus boost): typical user flow becomes "P1 meter → HA → MQTT publishes pv_surplus_w to SAT → SAT boosts target → heat pump runs harder on PV", while OTGW separately polls the heat pump via Modbus for visibility and exposes a "DHW setpoint boost on surplus" write that HA can trigger.

Related: TASK-640 (narrative dependency, not blocking — feature is architecturally independent from PV-surplus boost).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 New compile-time guard: entire Modbus subsystem is wrapped in #if defined(ESP32). ESP8266 build produces identical binary as without this task (verify via flash/RAM size diff)
- [ ] #2 New settings in a dedicated ModbusSection struct (separate from SAT): bEnabled (bool, default false), sHost (char[64]), iPort (uint16, default 502), iUnitId (uint8, default 1, range 0-247), iPollIntervalS (uint16, default 30, range 5-3600), iTimeoutMs (uint16, default 1000, range 100-5000), iMaxConsecutiveFailures (uint8, default 5, range 1-20)
- [ ] #3 Register map loaded from /modbus.json on LittleFS at boot. JSON schema documented in docs/features/modbus-tcp-client.md. Schema fields per register: name, address, type (u16/s16/u32/s32/float/bool), byte_order (AB/BA/ABCD/BADC/CDAB/DCBA, default AB), function (holding/input, default holding), scale (default 1.0), offset (default 0.0), unit, device_class (optional), writable (default false)
- [ ] #4 Register map limits: maximum 32 registers per map. JSON parse failure -> Modbus subsystem stays disabled at runtime with clear error in debug log, MQTT publishes modbus/status = config_error. No crash, no boot loop
- [ ] #5 Modbus library selection: use eModbus or emelianov/modbus-esp8266 (despite the name, supports ESP32). Decision documented in ADR (see AC #18). Choose based on: maintenance activity, TCP client support, license (MIT/BSD), code size on ESP32
- [ ] #6 Polling loop: ESP32 task (separate FreeRTOS task, stack ~4KB) polls all configured registers at iPollIntervalS interval. Connection lifecycle: open at start of poll cycle, read in batches, close. Persistent connections deferred to future task
- [ ] #7 Connection failure handling: after iMaxConsecutiveFailures consecutive failed polls, mark subsystem failed, publish modbus/status = failed, back off to 5-minute retry. Successful poll resets failure counter
- [ ] #8 MQTT subscribe for writable registers: set/<nodeId>/modbus/<register_name> accepts numeric payload. Written via function code 6 or 16. Result published to modbus/<register_name>/write_result (ok / failed / not_writable / range_error)
- [ ] #9 MQTT publish in new modbusPublishMQTT() function: each register as <topPrefix>/value/<nodeId>/modbus/<register_name> with scaled+offset value. Publish on change + heartbeat per existing publish-interval setting (reuse gating, do not invent new)
- [ ] #10 MQTT status topics: modbus/status (disabled/config_error/connecting/ok/failed), modbus/last_poll_ms, modbus/consecutive_failures
- [ ] #11 REST API: GET /api/v2/modbus/status, GET /api/v2/modbus/registers (all current values as JSON map), POST /api/v2/modbus/register/<name> (write)
- [ ] #12 REST API: GET /api/v2/modbus/config returns loaded map JSON. POST /api/v2/modbus/config accepts new JSON map, validates, persists, reloads
- [ ] #13 HA auto-discovery: each register as sensor (or binary_sensor for type=bool). Writable registers additionally as number entities with unit/device_class. Subsystem status as sensor
- [ ] #14 WebUI: new 'Modbus' page (visible only on ESP32 builds), with connection settings section and register map editor (read-only view + file upload). Status panel shows connection state, last poll, failures, per-register value table updated via REST poll
- [ ] #15 OpenAPI 3.0 spec updated with new endpoints
- [ ] #16 Documentation: new file docs/features/modbus-tcp-client.md with schema for modbus.json, byte-order explanation, polling/connection model, security considerations (LAN-only, no auth), supported data types, worked example for generic heat pump
- [ ] #17 Community register map collection: new directory docs/features/modbus-profiles/ with README.md explaining contribution flow. Seeded with one example profile labeled 'community-contributed, not vendor-endorsed'. License of profile JSON files: MIT
- [ ] #18 ADR: new ADR (next free number after TASK-640's ADR-104) 'Modbus TCP client as optional ESP32 side channel' documenting: why Modbus given OpenTherm-first scope, why TCP not RTU, why vendor-agnostic register map not vendor-specific code, why no SAT integration this iteration, library choice rationale, security model
- [ ] #19 NL manual chapter docs/manuals/nl/h11-modbus-tcp.md (or next free chapter number) and EN equivalent describing feature, configuration steps, heat pump use case. Both manuals clearly mark as experimental
- [ ] #20 Default behavior: with bEnabled = false (default), Modbus task not started, no FreeRTOS task, no LittleFS file read, no MQTT topics published. Zero runtime cost when disabled
- [ ] #21 Resource budget when enabled: total RAM footprint (task stack + register state + connection buffer) < 12KB on ESP32. Flash impact < 50KB. Validate before merge
- [ ] #22 Safety: no register write occurs without explicit user action (MQTT publish, REST call, WebUI button). No autonomous writes from firmware logic. SAT may NOT write to Modbus registers in this task (deferred to future task)
- [ ] #23 JSON schema versioning: modbus.json MUST contain schema_version: 1 at top level. Unknown future schema versions -> subsystem disabled at runtime, modbus/status = config_error, clear error in debug log. No crash, no boot loop
- [ ] #24 JSON config size limit: total modbus.json file size capped at 8KB. Files exceeding limit -> modbus/status = config_error, subsystem stays disabled. Enforced at load time before parsing
- [ ] #25 Schema bitmask support: optional per-register fields 'bitmask' (uint32, applied as AND after scale/offset) and 'bit' (uint8, 0-31, single-bit extraction). Compatible only with integer types (u16/s16/u32/s32) and bool. Invalid combinations (bitmask on float/string) -> config_error. Enables compressor_on/defrost/fault flag extraction from packed status registers
- [ ] #26 Schema string type: new register type 'string' with mandatory 'length' field (1-32 bytes). Decoded as ASCII (non-printable bytes replaced with '?'), published as MQTT string value. Mutually exclusive with bitmask/bit/scale/offset (those fields ignored when type=string)
- [ ] #27 Schema enum value-mapping: optional per-register 'enum' field as JSON object (e.g. {"0":"off","1":"heating","2":"cooling","3":"dhw"}). When present, MQTT publishes the mapped string value instead of the numeric value; unmapped values published as numeric. HA discovery declares the entity as sensor with options list when enum is present
- [ ] #28 Schema state_class for HA discovery: new optional per-register field 'state_class' (none/measurement/total/total_increasing, default measurement). Passed through to HA auto-discovery payload so kWh counters appear correctly in the HA Energy dashboard. Validated against the four allowed values at config load time
- [ ] #29 Modbus protocol exception handling: protocol-level exceptions (codes 0x01-0x0B: illegal function, illegal data address, illegal data value, slave device failure, acknowledge, slave busy, NAK, memory parity error, gateway path unavailable, gateway target device failed to respond) are distinguished from transport failures (connection timeout, TCP RST, DNS failure). Protocol exceptions do NOT increment consecutive_failures (only transport failures do), and surface as per-register diagnostics rather than subsystem-level failure
- [ ] #30 Per-register diagnostic topics: modbus/<register_name>/last_success_ms (ms since last successful read, uint32) and modbus/<register_name>/last_error (last Modbus exception name like illegal_data_address, or 'transport' for connection failure, or 'none' when register has been read successfully since boot). Updated after every poll attempt
- [ ] #31 Atomic multi-register reads: u32/s32/float register types MUST be read in a single Modbus frame (read of 2 consecutive registers in one request). The polling batcher may NEVER split a multi-register value across two separate read requests. Document this constraint in the batching code with a comment so future refactors don't break it
- [ ] #32 Read-back after write: after a successful write to a writable register, the firmware MUST trigger a single-register re-poll of that register within 2 seconds (independent of the regular poll cycle). The re-poll result is published normally via modbusPublishMQTT(), ensuring MQTT/HA reflect the new value without waiting for the next heartbeat
- [ ] #33 Write rate-limiting: minimum 500 ms between any two writes on the Modbus bus, AND minimum 1000 ms between two writes to the same register. Excess writes are rejected immediately with modbus/<register_name>/write_result = throttled (no Modbus traffic generated). Prevents accidental DoS of the heat pump from a misbehaving HA automation
- [ ] #34 First-poll burst publish: on subsystem (re)start (boot, re-enable, register map reload), the first successful poll publishes ALL register values via modbusPublishMQTT() regardless of the publish-interval gating. Prevents HA from showing 'unknown' for up to one heartbeat interval after boot
- [ ] #35 Discovery orphan cleanup on register map reload: when a register is removed from modbus.json and the map is reloaded, the previously published retained HA discovery topics for that register MUST be cleared (empty retained payload), AND retained value topics under <topPrefix>/value/<nodeId>/modbus/<removed_name> MUST be cleared. Follows ADR-093 orphan cleanup policy. Verify HA entity disappears within one discovery cycle
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-07-09: deferred to release 2.1.0 per maintainer — Modbus TCP heat-pump client is experimental, out of the 2.0.0 drain scope.

BLOCKED ON SCOPING, 2026-07-31 (backlog-drain triage). A Modbus TCP client is new feature work of epic size (register maps per heat-pump vendor, polling model, settings surface, HA discovery shape, error/timeout semantics), not backlog drainage. Starting it from the current one-line description would mean inventing the requirements. UNBLOCKS WHEN: the maintainer scopes it, at minimum which heat pumps to target and whether it is read-only telemetry or also control.

2026-09-30 record correction (status stays To Do).
- The 2026-07-31 'BLOCKED ON SCOPING' note is wrong. It speaks of a 'one-line description', but the task has a full description and 35 ACs that already answer both of its questions: vendor-agnostic (users supply a JSON register map on LittleFS, community profiles in docs/features/modbus-profiles/, no vendor code in firmware) and polling read with a small write surface (no master mode, no scan/discovery).
- The real gate is the schedule: milestone 2.1.0 (labels milestone-v2.1.0, deferred-from-v2.0.0), i.e. after 2.0.0 GA, plus the maintainer's go.
- At pickup, per the 2026-09-30 triage: re-check the ACs against today's code (several predate the 2.0.0 async rework and may be stale); weigh Home Assistant core's own Modbus integration as an alternative for users; budget the TCP pcb pool (a polling client adds TIME_WAIT pcbs, 2*MSL = 120 s each).

2026-10-01: the maintainer keeps this deferred to milestone 2.1.0 until 2.0.0 ships (asked during the backlog drain; the 2.0.0 bench backlog is the bottleneck). No plan written.

2026-10-03: picked up by mistake during a 'pick up all tasks' sweep. The 2026-10-01 note above keeps this deferred to 2.1.0 until 2.0.0 ships, so it is back to To Do. A read-only planning pass ran anyway (no code): one implementation plan plus two adversarial verifications, kept out of the repo at %LOCALAPPDATA%/OTGW-capture/research-2026-10-03/task641-*.md. Both verifiers accept the direction (an in-tree client on a persistent connection, behind an approval gate) but found 6 and 8 wrong or unproven claims; reconcile them before any ADR is drafted. Examples:
- the TIME_WAIT arithmetic (lwIP caps pcbs at 16 including TIME_WAIT, and recycles the oldest, so a 30 s poll floor solves nothing);
- a static 260 B frame buffer that breaks the plan's own 256 B .bss budget.

2026-10-06: maintainer decision: stays parked (To Do); no plan or code until asked.

2026-10-22 cycle: skipped. AC14 (new Modbus web page) cannot fit the LittleFS image until TASK-1294 restores headroom (664 of 768 KiB used after TASK-1281); AC5/AC18 add a new library and an ADR (~50 KB flash, FreeRTOS task) for an experimental feature no tester has asked for, which is a maintainer scope decision; verification needs a Modbus TCP heat pump or a simulator on the bench. Resume after TASK-1294 and an explicit go.

Triage 2026-11-02 (beta.5, origin/dev 6c41cc696) in code: no Modbus code; deferred to 2.1.0.

2026-11-04 Robert (interactive): moved to milestone 2.1.0, out of the 2.0.0 scope.

Robert 2026-11-05 (session, AskUserQuestion): parked; nobody works on it until Robert releases it (HTTPS epic: the no-HTTPS rule, ADR-003, stays).

2026-12-06 23:57 otgw-architect: PARKED for 2.1.0 or later, kept open (not Done). Robert, interactive 2026-12-06 23:56 (relayed by the coordinator at 23:57, no DM id), verbatim: 'Alles parkeren.' Reason: a new subsystem; the app image is at about 94 % of the slot, so it does not fit 2.0.0.
<!-- SECTION:NOTES:END -->
