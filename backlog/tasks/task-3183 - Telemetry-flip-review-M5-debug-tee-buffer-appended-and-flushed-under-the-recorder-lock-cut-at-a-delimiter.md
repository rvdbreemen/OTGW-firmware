---
id: TASK-3183
title: >-
  Telemetry flip review M5: debug tee buffer appended and flushed under the
  recorder lock, cut at a delimiter
status: Done
assignee: []
created_date: '2026-12-02T07:57:00Z'
updated_date: '2026-12-03 23:00'
labels:
  - remote-telemetry
  - flip-review
milestone: 2.0.0
dependencies: []
ordinal: 1211000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Flip review 2026-12-02 M5. Fixed in 01afa6536. Evidence: tests/test_remote_telemetry_tee.py (2 OK, mutant red).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test on the real TeeLine + scrub: SSID/IP split over the 256-byte border never reaches the record in parts; red on the old flush-at-last-byte
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-03 23:5x otgw-poc-dev, wt-poc-3194 at dd9cb0a09 (origin/dev + 3210): python tests/test_remote_telemetry_<name>.py tee.py: Ran 7 tests OK (61 s); the lost-write mutant and the flush-at-last-byte mutant are red. Host only.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Already implemented before this session; this run is the evidence (2026-12-03, python tests/test_remote_telemetry_*.py on wt-poc-3194 dd9cb0a09: privacy_sample 2 OK, privacy_wiring 10 OK, scrub_vectors 2 OK, tee 7 OK, races 4 OK; mutants red). Covers: host behaviour on the real encoder, scrub and parsers. Does NOT cover: any running unit, the final consent wording in the UI.
<!-- SECTION:FINAL_SUMMARY:END -->
