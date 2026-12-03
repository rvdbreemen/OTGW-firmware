---
id: TASK-3185
title: 'Telemetry flip review M6: Start() drops capture from before the consent'
status: Done
assignee: []
created_date: '2026-12-02T08:04:00Z'
updated_date: '2026-12-03 23:01'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1213000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Flip review M6. Fixed in 01afa6536. tests/test_remote_telemetry_start_drops.py (wiring, red on old Start).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Start and Stop share remoteTelemetryDropCaptured(); wiring test red on old Start
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 00:0x otgw-poc-dev: Robert's decision (DM reply 1578184127818113025 to question 1578183985706827847, via coordinator 00:02): option A, capture from before the consent is dropped (= code today). Documented in docs/telemetry/field-list.md (consent-text deviation list area). Evidence: python tests/test_remote_telemetry_start_drops.py: Ran 2 tests OK (Start and Stop both call remoteTelemetryDropCaptured; red on the old Start); code RemoteTelemetryDevice.h:1700-1726. Wiring test only, no run on a unit.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Robert chose A (DM 1578184127818113025, reply to 1578183985706827847): pre-consent capture is dropped. Code already did this; the docs now say so (field-list.md). Evidence: start_drops wiring test 2 OK. Covers the shared drop function at Start and Stop in source. Does not cover behaviour on a unit.
<!-- SECTION:FINAL_SUMMARY:END -->
