---
id: TASK-3315
title: >-
  A short MQTT broker restart without persistence loses the retained OT topics
  and the HA discovery configs; discovery keeps growing for minutes (bench
  2026-12-07 .76)
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-07T09:08:12Z'
labels:
  - mqtt
  - discovery
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1284000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found on the TASK-3259 bench (.76, throwaway broker without persistence, bench-tester 09:44-09:53): the SAT core and echo topics were back within 10 s, no reboot, min free heap 26680, but the HA discovery topic count kept growing over 4 minutes (44, 154, 206). The connect path (MQTTstuff.ino, offline <= MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS) skips the republish and the discovery reset, because a short outage is assumed to be a network blip; a broker restart without persistence inside that time loses ALL retained topics (OT values, discovery configs). TASK-3259 handles only the held-back SAT echo (scope note C1 of the architect review: the general fix changes the ADR-100/ADR-174 contract, needs an ADR). This task is for that general question: detect a broker restart (for example a session-present false in the CONNACK, or the retained birth/availability topic missing) and republish OT values and discovery, paced under ADR-265/ADR-088. Needs an ADR through the architect before any code.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Architect decides the detection rule and records it in an ADR (Proposed, accepted by Robert)
- [ ] #2 Host test red on the current code, green on the fix: a short outage with a broker that lost its retained state republishes OT values and discovery once, paced; a plain network blip does not
- [ ] #3 Bench: broker restarted without persistence in less than 5 min on a no-PSRAM and a PSRAM unit: retained OT topics and discovery back within a stated time, heap/outbox log, no WS drop
<!-- AC:END -->
