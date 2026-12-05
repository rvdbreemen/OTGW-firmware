---
id: TASK-3215
title: >-
  ADR-313 evidence: bench the mbedTLS PSRAM-first allocator hook (Verification
  items 1-6) before acceptance
status: To Do
assignee: []
created_date: '2026-12-03T09:43:00Z'
updated_date: '2026-12-05T07:54:00Z'
labels:
  - adr
  - bench
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1222000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-313 (Proposed, docs/adr) fails the Evidence gate: Verification items 1-6 have not been run. Robert's 'accept all' (2026-12-03 00:05) cannot replace missing bench evidence. This task collects that evidence on the first build that carries the hook, run by otgw-bench-tester; otgw-dev owns the build.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 PSRAM unit: WPA2 join after boot plus 10 forced reconnects; no failed join, join times in the range of the build without the hook (WPA3 recorded as tested or not tested)
- [ ] #2 OTA update while a telemetry TLS session is open completes and the new image boots
- [ ] #3 LittleFS writes during a TLS handshake: no crash, no cache-disabled exception in the core dump
- [ ] #4 Internal heap minimum free and largest block over at least 2 h, with and without the hook: not worse with the hook
- [ ] #5 Board without PSRAM with the hook: WiFi join, 10 reconnects and an MQTT session as without the hook; remoteTelemetryTlsRefused stays 0
- [ ] #6 remoteTelemetryTlsRefused and lost_* from /api/v2/health recorded at the end of every run; evidence folder and githash in the notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 08:5x otgw-docs: milestone set to 2.0.0 (was none or 2.1.0). Reason: Robert decided today (interactive, relayed by the coordinator 08:50) that remote telemetry is IN 2.0.0.
<!-- SECTION:NOTES:END -->
