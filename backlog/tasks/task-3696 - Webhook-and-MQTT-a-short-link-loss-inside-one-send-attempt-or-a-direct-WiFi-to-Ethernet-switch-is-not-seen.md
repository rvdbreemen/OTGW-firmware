---
id: TASK-3696
title: >-
  Webhook and MQTT: a short link loss inside one send attempt or a direct WiFi
  to Ethernet switch is not seen
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-22T02:52:54Z'
updated_date: '2026-12-25T13:29:15Z'
field_updated_at:
  content: '2026-12-25T13:29:15.187Z'
labels:
  - bug
  - network
  - webhook
  - mqtt
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3675000
workflow_history:
  - at: '2026-12-25T13:29:15Z'
    checked: {ac: [3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3617 (second read by the architect, beta.710). Part 1, webhook: webhookTaskBody() samples isUplinkUp() before and after an attempt (webhook.ino:301 and :306), so a link that drops and returns inside attempt 3 counts as giving up and the latched state is not sent again. The same holds for a direct WiFi to Ethernet switch, where isUplinkUp() stays true (switchToEthernet() sets eMode first, Ethernet.ino:242). Idea: a link change counter compared before and after the attempt, also raised in switchToEthernet(); about 4 B of static RAM. Part 2, MQTT, there before beta.710 and found by reading only: after a WiFi to Ethernet switch startMQTT() enters MQTT_STATE_INIT, which asks for a graceful disconnect on a socket of the closed interface; the client only gives up after twice the keepalive of 60 s without an answer (espMqttClient MqttClient.cpp:469), so up to 120 s without MQTT is expected.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Part 2 is reproduced first: the time from the switch to the next CONNACK is measured on a unit or in a faithful simulation; when it is not reproduced, this part is closed with that evidence
- [x] #2 Webhook: a host test on the real webhookTaskBody() is red on the current code and green on the fix for a link that drops and returns within attempt 3 and for a direct WiFi to Ethernet switch; the state is redelivered once
- [x] #3 MQTT, when reproduced: after a WiFi to Ethernet switch the client reconnects without waiting for the keepalive timeout; same measurement before and after
- [x] #4 evaluate.py --quick shows no new FAIL and scripts/check_static_ram.py passes on the build
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Measure part 2 first, no MQTT fix before it is reproduced. (1) MQTT: simulation with the real espMqttClient and the real handleMQTT(); the socket below it behaves as read in the esp-idf and esp-lwip sources of the core we link; one control scenario must show the long wait. (2) Webhook: two failing cases first (link back within attempt 3, WiFi to Ethernet within attempt 3), then netLinkStamp(): number of uplink drops plus the active interface, compared before and after an attempt. No change in Ethernet.ino, because switchToEthernet() sets eMode before it turns WiFi off. Callers read: webhookTaskBody() is the task body of startWebhookTask(); netLinkEdgeTick() <- doBackgroundTasks(). (3) evaluate.py --quick and check_static_ram.py on the build; 4 B of static RAM. Version beta.763.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23: the first release candidate waits for this task (Robert, DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).

Webhook part (beta.763), 2026-12-23: test_net_link_loss_services_3617 has three new tests. On the dev sources (c0fa2d078) 3 of 28 fail at 09:15, exactly the new ones: link back within attempt 3 and WiFi to Ethernet within attempt 3 both end with attempts=3 queued=1, so the state is never sent again; the third is the test of the new netLinkStamp(). With the fix 28 of 28 OK at 09:11, and the state is queued once more. Also OK with the fix: test_webhook_task_when_used 10, test_weather_worker_handoff 16. Fix: the attempt compares netLinkStamp() (drops of the uplink plus the active interface) before and after the send. One new static of 4 B. Limit: a drop shorter than one pass of the main loop is not counted. A message can arrive twice when the server got it and only the answer was lost. Host tests only, no unit.

MQTT part, measured 2026-12-23 09:26 with tests/test_mqtt_switch_to_wire_3696.py (real espMqttClient and real handleMQTT(), simulated socket and clock): NOT reproduced. From startMQTT() at the end of the switch to the next CONNACK: 3.0 s in all 8 cases where lwIP aborts the old connection (0 to 3 s after the switch, 0 or 20 messages waiting) and 3.0 s in both cases without any abort. Control: a full send buffer AND no abort gives 144.2 s, so the simulation can show the long wait. That case needs the abort to be missing; in the sources of our core (esp-idf 9bb7aa84fe, esp-lwip ebabd6d7) switching WiFi off clears the address and tcp_netif_ip_addr_changed() aborts every connection from it. So the 120 s of the description does not occur and this part closes without a fix (AC1). AC3 applies only when reproduced, so it does not apply. Limit: the behaviour of the socket is read from source and modelled, not measured on a unit; the 3.0 s is simulated time with a broker that answers in 20 ms.

test_otd_engine_network_down on this lane: 6 OK (09:25). Architect, class A read of d6d30d272: no blocker; nit for later: the log line says 'network down' also when the link is back or moved. AC4: evaluate.py --quick 0 failed; check_static_ram.py waits for the build (this change adds 4 B).

AC4, 2026-12-23: evaluate.py --quick on the lane: 120 checks, 112 passed, 0 warnings, 0 failed. scripts/check_static_ram.py on the ELF of beta.767 (sha256 aa8adefa): exit 1, +528 B, with the baseline of beta.750; exit 0, delta +0, with the baseline of beta.767, raised on Robert's words, quoted in the baseline commit together with the bench numbers. This task takes 4 B of the 528 B. AC3 does not apply: the MQTT part was not reproduced (AC1). To In Review: a field signal of a public beta with this change is still needed.

2026-12-25 otgw-docs, evidence opened and read back. #3 applies only "when reproduced", and that condition is not met: tests/test_mqtt_switch_to_wire_3696.py gives a new connection 3.0 s after the switch in all cases where the old connection is ended, and the measurement of #1 closed this part without a fix. So nothing had to be repaired. This is not a waiver. Limit, as noted before: simulated time and a modelled socket, not a unit. The task stays In Review for the field signal of the webhook part.
<!-- SECTION:NOTES:END -->
