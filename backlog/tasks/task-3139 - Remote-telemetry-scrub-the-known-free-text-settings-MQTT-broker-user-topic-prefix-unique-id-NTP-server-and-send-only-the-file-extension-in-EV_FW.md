---
id: TASK-3139
title: >-
  Remote telemetry: scrub the known free-text settings (MQTT broker, user, topic
  prefix, unique id, NTP server) and send only the file extension in EV_FW
status: To Do
assignee: []
created_date: '2026-11-27T20:06:00Z'
labels:
  - bug
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1189000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Privacy review follow-up F1 and F2 (otgw-architect review of docs/telemetry/field-list.md 1c19796a0, coordinator decision 2026-11-27: not blocking beta 1 because the approved consent text lists broker, user, topic names and NTP under 'Not removed today'). F1: these strings are known at run time; mask them with diagScrubWord like the SSID, in debug text, topics and values. F2: the EV_FW text is a user-chosen file name; send the extension only. Ready-made edit: lane-poc-priv scratch plan in the session of otgw-poc-dev: diagScrubAll / diagPrepareMqtt / diagPrepareBody / diagFwClass in localRecording.h and the cached words in RemoteTelemetryDevice.h.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test on the real localRecording.h scrubs each of: MQTT broker name, MQTT user, topic prefix, unique id and NTP server, in a debug line and in a topic and a value; red on a mutant that skips the word list
- [ ] #2 EV_FW sends the extension only (.hex, .bin, none): host test on the real function, wiring check on RemoteTelemetryDevice.h
- [ ] #3 docs/telemetry/field-list.md and the consent text deviation list are updated
<!-- AC:END -->
