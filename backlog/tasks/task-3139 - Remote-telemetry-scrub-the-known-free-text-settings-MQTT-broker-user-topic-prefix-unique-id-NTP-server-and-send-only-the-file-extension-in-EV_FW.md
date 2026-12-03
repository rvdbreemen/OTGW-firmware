---
id: TASK-3139
title: >-
  Remote telemetry: scrub the known free-text settings (MQTT broker, user, topic
  prefix, unique id, NTP server) and send only the file extension in EV_FW
status: Done
assignee: []
created_date: '2026-11-27T20:06:00Z'
updated_date: '2026-12-03 23:00'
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
- [x] #1 A host test on the real localRecording.h scrubs each of: MQTT broker name, MQTT user, topic prefix, unique id and NTP server, in a debug line and in a topic and a value; red on a mutant that skips the word list
- [x] #2 EV_FW sends the extension only (.hex, .bin, none): host test on the real function, wiring check on RemoteTelemetryDevice.h
- [x] #3 docs/telemetry/field-list.md and the consent text deviation list are updated
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-03 23:5x otgw-poc-dev, wt-poc-3194 at dd9cb0a09 (origin/dev + 3210): python tests/test_remote_telemetry_<name>.py privacy_sample.py 2 OK (broker mqtt.thuis.example, MQTT user, top topic, unique id, NTP host, HA prefix, preset topic scrubbed in debug line, topic and value; mutants red); privacy_wiring.py 10 OK (EV_FW goes through diagFwClass, extension only; each setting reaches the word list); scrub_vectors.py 2 OK. AC3: docs/telemetry/field-list.md lines 73-76 (consent-text deviation list: broker/NTP) and 92-93 (F1 fixed, word list) already state it. Not verified: field-list.md vs the final consent wording in the web UI (ADR-309 keeps it English); on-unit behaviour.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Already implemented before this session; this run is the evidence (2026-12-03, python tests/test_remote_telemetry_*.py on wt-poc-3194 dd9cb0a09: privacy_sample 2 OK, privacy_wiring 10 OK, scrub_vectors 2 OK, tee 7 OK, races 4 OK; mutants red). Covers: host behaviour on the real encoder, scrub and parsers. Does NOT cover: any running unit, the final consent wording in the UI.
<!-- SECTION:FINAL_SUMMARY:END -->
