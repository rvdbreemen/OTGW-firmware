---
id: TASK-3215
title: >-
  ADR-313 evidence: bench the mbedTLS PSRAM-first allocator hook (Verification
  items 1-6) before acceptance
status: In Progress
assignee:
  - '@OMP-bench-tester'
created_date: '2026-12-03T09:43:00Z'
updated_date: '2026-12-31T10:17:00Z'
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
- [ ] #4 Internal heap minimum free and largest block over 60 min per arm, with and without the hook: not worse with the hook.
- [ ] #5 Board without PSRAM with the hook: WiFi join, 10 reconnects and an MQTT session as without the hook; remoteTelemetryTlsRefused stays 0
- [ ] #6 remoteTelemetryTlsRefused and lost_* from /api/v2/health recorded at the end of every run; evidence folder and githash in the notes
- [ ] #7 Field row F3 of TASK-3482 has a result: internal heap minimum and largest block from remote telemetry of PSRAM units on a build with the hook against one without, at least 2 h per arm; the hook arm is not worse than the noise seen between two no-hook windows, both numbers stated (split from AC4; Robert, interactive 21:55 and 'Ja, splitsen (Recommended)', interactive 11:42 via BlueFlame)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 08:5x otgw-docs: milestone set to 2.0.0 (was none or 2.1.0). Reason: Robert decided today (interactive, relayed by the coordinator 08:50) that remote telemetry is IN 2.0.0.

2026-12-11 otgw-docs, on the coordinator's order (no new task: this task is the ADR-313 evidence bench). Robert answered question 11 of 23 (ADR-313, mbedTLS PSRAM-first allocator hook) interactive 14:25 (the time the answer batch of questions 10 to 17 reached the coordinator; the harness gives no per-answer minute), by picking the option labelled 'A: bench voor de stable' (label as relayed by the coordinator): the six Verification checks are benched BEFORE the stable, by otgw-bench-tester, and ADR-313 is accepted only after the bench. Unit split: the board without PSRAM on marvin-otgw32 (OTGW32), the other checks on zaphod-classic-s3. They map to AC1 to AC6 above (WPA2 join with 10 reconnects and WPA3 if a network exists; OTA during an open TLS session; LittleFS writes during a handshake; 2 h heap with and without the hook; the board without PSRAM; the health counters at the end of every run). Milestone stays 2.0.0. Nothing ticked.

Robert, 2026-12-16, interactive 21:55: "Ik wil niet dat je 24uur soaks doet, dat doen de testers voor mij, met remote telemetry. Dus stop daarmee in AC's. Verder kort de ACs in naar 60min, en kijk wat er al gedaan is." AC4 changed from over at least 2 h to over 60 min per arm; the longer window is TASK-3482 row F3.

2026-12-18 otgw-architect, on the coordinator's order. Split of AC4 into a bench part and a field part. Robert, interactive 11:42 via BlueFlame: "Ja, splitsen (Recommended)". AC4 now holds only the bench part (60 minutes per arm); the longer window became its own AC7, which is field row F3 of TASK-3482 (at least 2 h per arm from remote telemetry; decision line in that task's notes).

2026-12-31 10:16 Q42=A (Robert): ADR-313 bench still via TASK-3215 (~60 min/build/unit) after 2.0.3, then accept; no waiver.
<!-- SECTION:NOTES:END -->
