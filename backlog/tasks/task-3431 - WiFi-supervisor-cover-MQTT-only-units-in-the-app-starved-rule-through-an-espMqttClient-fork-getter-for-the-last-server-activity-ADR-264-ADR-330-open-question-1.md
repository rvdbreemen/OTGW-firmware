---
id: TASK-3431
title: >-
  WiFi supervisor: cover MQTT-only units in the app-starved rule through an
  espMqttClient fork getter for the last server activity (ADR-264, ADR-330 open
  question 1)
status: To Do
assignee: []
created_date: '2026-12-12T06:48:45Z'
labels:
  - wifi
  - watchdog
  - heap
  - needs-maintainer-ok
milestone: 2.1.0
dependencies:
  - TASK-2038
priority: low
ordinal: 1364000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-2038 and ADR-330. Robert, interactive 2026-12-12, item 8 A (option label, record OTGW-field-data/_comms/robert_dm_answers_2026-12-12.md): defer the espMqttClient fork change, follow-up task. Until this task an MQTT-only unit is a quiet unit under ADR-330 Decision 6 and keeps the ADR-258 rule (item 7 A). The client's last server activity (_lastServerActivity, src/libraries/espMqttClient/src/MqttClient.cpp:403) is private, and the library is a vendored fork copy that changes only through ADR-264. Starting this task needs Robert's go.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A fork change of espMqttClient, made through the ADR-264 fork process (fork tag, vendored byte copy, provenance hash test), exposes the last server activity as a public read-only getter; no other library change
- [ ] #2 An ADR amending ADR-330, accepted by Robert before any firmware change, decides whether the MQTT keepalive answer counts as progress and MQTT enabled as demand
- [ ] #3 Host test on the real supervisor state machine: an MQTT-only unit under a starved heap with no server activity in the window is acted on, one with a keepalive answer in the window is not; red on the code before the change, green after
- [ ] #4 Bench run by otgw-bench-tester: heap hold (telnet key H) on an MQTT-only unit without REST clients, telnet lines and reboot reason match the amending ADR
<!-- AC:END -->
