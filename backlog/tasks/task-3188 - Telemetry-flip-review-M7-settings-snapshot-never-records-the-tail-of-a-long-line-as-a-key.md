---
id: TASK-3188
title: >-
  Telemetry flip review M7: settings snapshot never records the tail of a long
  line as a key
status: Done
assignee: []
created_date: '2026-12-02T08:14:00Z'
updated_date: '2026-12-03 23:00'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1216000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Flip review M7. Fixed in 01afa6536. tests/test_remote_telemetry_races.py.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Real snapshotReadLine/ParseLine on the host: a long line gives (cut), the next line survives; mutant red
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-03 23:5x otgw-poc-dev, wt-poc-3194 at dd9cb0a09 (origin/dev + 3210): python tests/test_remote_telemetry_<name>.py races.py: Ran 4 tests OK (77 s): real snapshotReadLine/ParseLine, long line gives (cut), next line survives; mutant red. Host only.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Already implemented before this session; this run is the evidence (2026-12-03, python tests/test_remote_telemetry_*.py on wt-poc-3194 dd9cb0a09: privacy_sample 2 OK, privacy_wiring 10 OK, scrub_vectors 2 OK, tee 7 OK, races 4 OK; mutants red). Covers: host behaviour on the real encoder, scrub and parsers. Does NOT cover: any running unit, the final consent wording in the UI.
<!-- SECTION:FINAL_SUMMARY:END -->
