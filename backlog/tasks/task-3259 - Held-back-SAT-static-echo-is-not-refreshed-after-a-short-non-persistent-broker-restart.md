---
id: TASK-3259
title: >-
  Held-back SAT static echo is not refreshed after a short non-persistent broker
  restart
status: To Do
assignee: []
created_date: '2026-12-04T17:35:00Z'
updated_date: '2026-12-05T08:11:00Z'
labels:
  - sat
  - mqtt
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1247000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Limit found in the TASK-3129 review (2026-12-04). While SAT is held back, the static sat/* settings echo runs only on a boot, a SAT setting change, a full republish request (broker offline for more than 5 minutes, or Home Assistant online, ADR-174 epoch) or its own retry. A broker that restarts WITHOUT persistence in 5 minutes or less loses the retained echo topics (about 47 seen on the bench) and they stay gone until one of those triggers (SATcontrol.ino satGatedEchoStep, MQTTstuff.ino MQTT_REPUBLISH_OFFLINE_THRESHOLD_MS). A controlling unit is covered by the full pass every tick. Options: A accept and document; B one echo after every MQTT reconnect regardless of the offline time (a rearm in the reconnect path; small, own bump and bench). Not a blocker of TASK-3129.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Decision recorded: accept and document, or one echo per MQTT reconnect
- [ ] #2 If the reconnect echo is chosen: a host test red on the current code, green on the fix, and a bench read
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.
<!-- SECTION:NOTES:END -->
