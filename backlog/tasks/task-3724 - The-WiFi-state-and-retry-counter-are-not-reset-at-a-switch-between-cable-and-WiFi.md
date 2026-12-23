---
id: TASK-3724
title: >-
  The WiFi state and retry counter are not reset at a switch between cable and
  WiFi
status: In Review
assignee:
  - '@claude'
created_date: '2026-12-23T07:19:45Z'
updated_date: '2026-12-23T10:34:15Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3687000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
wifiState and wifiRetryCount are set only inside loopWifi(), which returns early while the cable is active, and switchToWiFi() does not touch them (read at origin/dev 13d4f4bae). A left-over state makes the access point of a unit without stored WiFi open at once or never at the next outage. Host run on the real code: two outages of 90 s give an access point after 60 s in the first and none in the second; three of 15 s with 2 minutes between give one at once in the third (OTGW-field-data/_comms/task-3723-no-mdns/outage-run/result.txt). Plan: switch-plan-v2.md unit A. The network mode items come from arch_switch_read_2026-12-23.md items 6 and 7. Robert approved the task and its gate on the first release candidate (DM 1585194164726014025 and 1585194198347292713, answers to DM 1585193932424351805).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 After every switch the access point of a unit without stored WiFi opens after the full two attempts, never earlier and never missing (red and green on the real loopWifi)
- [x] #2 A unit with stored WiFi reconnects in every order of pulling and returning the cable
- [x] #3 The MQTT network mode names the real network after a switch
- [ ] #4 A field signal of a tester on a cable is read back and quoted in the notes
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Part A of _comms switch-plan-v2, in set 1 (order of the coordinator, 2026-12-23 08:19).
1. switchToWiFi() calls wifiStartFreshAttempt() after WiFi.begin(). That helper in networkStuff.ino sets wifiBootConnectPending, so loopWifi() takes the attempt over as after a boot: fresh 30 s timer, retry counter 0, state CONNECTING.
2. MQTT mode (items 6 and 7 of the architect): switchToWiFi() sets ethModePubPending, and loopEthernet() sends the network that is in use once the broker is connected. The publish of "wifi" over the lost cable goes.
Affected callers (scripts/graph.py affected): switchToWiFi() and the drain are called only from loopEthernet(), which runs in doBackgroundTasks(). loopWifi() itself does not change.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-23, otgw-dev, host test on the real loopWifi(), loopEthernet() and switch functions with a model of the libraries (tests/test_net_switch_model.py, class WifiStartsFreshAfterTheCable).
CAUSE: the state and the retry counter of loopWifi() were kept over a switch to the cable. After an outage with the access point open the state is AP_FALLBACK, and in that state nothing opens the access point again.
RED on beta.752 (c3e7a0b78), 4 of 5: three outages of 90 s gave an access point only in the first; four outages of 25 s made it open too early in a later one; the same with a stored network that is away, with an hour between the outages; and the MQTT mode stayed "ethernet" on WiFi.
GREEN on the fix, all 5: the access point opens 60 s after every switch to WiFi, never earlier, never missing (AC1). A stored network is joined again in every order, also with the router away in between, with 15, 40, 120 and 700 s on the cable between the outages; that test was green on the old code too and guards the change (AC2). The last delivered MQTT mode names the network in use after each of three switches (AC3).
From the pull of the cable the access point takes 65 to 70 s: 5 to 10 s to see that the cable is gone (two checks), then two attempts of 30 s.
ALSO RUN on the changed code: test_eth_dhcp_once_3641 37 OK, test_eth_dns_kept_3629 10 OK, test_eth_switch_clears_ap_fallback_3630 3 OK.
OPEN: AC4, a field signal of a tester on a cable. The bench has no unit with a cable.

2026-12-23, found in the read of otgw-dev-2, NOT changed for the release candidate: (1) loopEthernet() clears the pending MQTT mode also when the publish was refused for low memory, so the topic can keep the old network until the next switch. (2) A unit that was switched off, moved from cable to WiFi and started again keeps the retained "ethernet" on the broker, because the topic is sent only after a switch. Both are older behaviour.

2026-12-23, found by otgw-dev-2 in the read of beta.754, NOT changed: a unit without a stored network and with the setting "no portal at start" on gets no access point when its cable goes out, because wifiNextStateAfterFailedAttempt() keeps trying WiFi. At boot the same unit does open the portal. Older behaviour; TASK-3485 (the setup portal in an outage) solves it.

2026-12-23, otgw-dev: in build beta.767+6b74042 (commit 6b7404298): build SUCCESS, evaluate.py --quick 120 checks, 0 failed, 0 warnings. The area tests of set 1 ran on this source (rc1_test.log, 45 files): all green after two repairs in tests only. OPEN: AC4, a field signal of a tester on a cable from the public beta that carries this code.
<!-- SECTION:NOTES:END -->
