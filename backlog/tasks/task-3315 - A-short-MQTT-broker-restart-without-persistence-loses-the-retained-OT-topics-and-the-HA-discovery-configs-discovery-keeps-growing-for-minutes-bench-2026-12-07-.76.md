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
updated_date: '2026-12-07T10:22:59Z'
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

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 11:3x (otgw-dev), evidence from the .63 broker-restart run (bench-tester, 574+46af8c8, SAT enabled not active, throwaway broker without persistence, stop 11:14:10 for 42 s, restart empty 11:14:52; bench-63/2026-12-07_3259_574_46af8c8/restart_log.txt, 32 samples of 6 s): retained topics 2 at +8 s, 29 at +50 s (sat 0), 45 at +67 s (sat 13), 80 at +83 s (sat 45), 110 at +102 s (sat 74, OTGW 95 = baseline level); the homeassistant discovery topics grow about one per 6 s from +50 s: 8 at +50 s, 15 at +94 s, 30 at +200 s (baseline on that broker 15, a unit publishes about 39-47 discovery ids), not finished at the end of the run. So after the TASK-3259 echo the SAT and OT topics are back in about 100 s while the discovery refill is the slow one, by design of the drip (ADR-088 deferral, ADR-265 pacer). No new code evidence about the cause of the slow pace; the question for the ADR is whether a detected broker restart should raise the drip rate or only the order. Heap during the refill: min free 17828 (at +25 s, before any sat topic), hd_min_free_heap 12472 -> 12212 at +14 s (also before any sat topic), 2 of 32 device/info answers HTTP 503 (+83, +89 s).
<!-- SECTION:NOTES:END -->
