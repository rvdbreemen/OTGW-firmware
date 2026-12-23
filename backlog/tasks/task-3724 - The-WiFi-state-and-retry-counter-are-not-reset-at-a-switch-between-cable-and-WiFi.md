---
id: TASK-3724
title: >-
  The WiFi state and retry counter are not reset at a switch between cable and
  WiFi
status: To Do
assignee: []
created_date: '2026-12-23T07:19:45Z'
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
- [ ] #1 After every switch the access point of a unit without stored WiFi opens after the full two attempts, never earlier and never missing (red and green on the real loopWifi)
- [ ] #2 A unit with stored WiFi reconnects in every order of pulling and returning the cable
- [ ] #3 The MQTT network mode names the real network after a switch
- [ ] #4 A field signal of a tester on a cable is read back and quoted in the notes
<!-- AC:END -->
