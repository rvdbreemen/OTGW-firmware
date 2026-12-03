---
id: TASK-3140
title: >-
  Remote telemetry: never-collected sample test on a real encoder record
  (ADR-302 Verification, TASK-3135 AC 2)
status: Done
assignee: []
created_date: '2026-11-27T20:10:00Z'
updated_date: '2026-12-03 23:00'
labels:
  - bug
  - telemetry
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1190000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Required by ADR-302 Verification bullet 1 and by TASK-3135 AC 2: one host test builds a record with the real rtel::Recorder from a sample that carries every never-collected item (MAC bare hex and with ':', IPv4, SSID, host name, MQTT user, e-mail pattern, a unique_id topic, lat/lon) after the same redaction functions the firmware calls, and finds zero hits; a mutant that leaks one of them turns it red. Without it the privacy AC of TASK-3135 cannot close and the beta ships with 3135 open (otgw-architect). Follow-up of F5 in _comms/review_telemetry_field_list_1c19796a0_2026-11-27.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The sample test exists and finds zero hits for every item of the never-collected list on a record encoded by the real codec
- [x] #2 A mutant that leaks one item (address, MAC, SSID, host name, e-mail, location) makes it red
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-03 23:5x otgw-poc-dev, wt-poc-3194 at dd9cb0a09 (origin/dev + 3210): python tests/test_remote_telemetry_<name>.py privacy_sample.py: Ran 2 tests OK (125 s): real rtel::Recorder record built from a sample with every never-collected item, zero hits; test_each_mutant_leaks_exactly_what_it_breaks: each MUTANTS entry leaks exactly the item it breaks (red). Not verified: a record from a running unit (host only).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Already implemented before this session; this run is the evidence (2026-12-03, python tests/test_remote_telemetry_*.py on wt-poc-3194 dd9cb0a09: privacy_sample 2 OK, privacy_wiring 10 OK, scrub_vectors 2 OK, tee 7 OK, races 4 OK; mutants red). Covers: host behaviour on the real encoder, scrub and parsers. Does NOT cover: any running unit, the final consent wording in the UI.
<!-- SECTION:FINAL_SUMMARY:END -->
