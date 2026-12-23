---
id: TASK-3696
title: >-
  Webhook and MQTT: a short link loss inside one send attempt or a direct WiFi
  to Ethernet switch is not seen
status: To Do
assignee: []
created_date: '2026-12-22T02:52:54Z'
updated_date: '2026-12-23T07:24:18Z'
labels:
  - bug
  - network
  - webhook
  - mqtt
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3675000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3617 (second read by the architect, beta.710). Part 1, webhook: webhookTaskBody() samples isUplinkUp() before and after an attempt (webhook.ino:301 and :306), so a link that drops and returns inside attempt 3 counts as giving up and the latched state is not sent again. The same holds for a direct WiFi to Ethernet switch, where isUplinkUp() stays true (switchToEthernet() sets eMode first, Ethernet.ino:242). Idea: a link change counter compared before and after the attempt, also raised in switchToEthernet(); about 4 B of static RAM. Part 2, MQTT, there before beta.710 and found by reading only: after a WiFi to Ethernet switch startMQTT() enters MQTT_STATE_INIT, which asks for a graceful disconnect on a socket of the closed interface; the client only gives up after twice the keepalive of 60 s without an answer (espMqttClient MqttClient.cpp:469), so up to 120 s without MQTT is expected.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Part 2 is reproduced first: the time from the switch to the next CONNACK is measured on a unit or in a faithful simulation; when it is not reproduced, this part is closed with that evidence
- [ ] #2 Webhook: a host test on the real webhookTaskBody() is red on the current code and green on the fix for a link that drops and returns within attempt 3 and for a direct WiFi to Ethernet switch; the state is redelivered once
- [ ] #3 MQTT, when reproduced: after a WiFi to Ethernet switch the client reconnects without waiting for the keepalive timeout; same measurement before and after
- [ ] #4 evaluate.py --quick shows no new FAIL and scripts/check_static_ram.py passes on the build
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23: the first release candidate waits for this task (Robert, DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).
<!-- SECTION:NOTES:END -->
