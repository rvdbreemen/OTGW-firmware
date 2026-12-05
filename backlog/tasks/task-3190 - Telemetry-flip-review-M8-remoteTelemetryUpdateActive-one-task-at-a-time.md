---
id: TASK-3190
title: 'Telemetry flip review M8: remoteTelemetryUpdateActive one task at a time'
status: Done
assignee: []
created_date: '2026-12-02T08:19:00Z'
updated_date: '2026-12-05T06:24:00Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
ordinal: 1218000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Flip review M8. Fixed in 01afa6536. tests/test_remote_telemetry_races.py.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 8 threads never inside the Claim together; always-grant mutant red
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs bookkeeping sweep (coordinator order 07:21): ran python tests/test_remote_telemetry_races.py -v once on origin/dev 91531a831 in wt-sweep: Ran 4 tests OK in 43 s; test_real_headers_green (8 threads never inside the claim together, real header) and test_a_claim_that_always_grants_runs_two_tasks_at_once (always-grant mutant detected, i.e. red) both ok.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
M8 fixed in 01afa6536. AC1: tests/test_remote_telemetry_races.py run on origin/dev 91531a831: 4 tests OK; real headers green with 8 threads never inside the claim together, and the always-grant mutant is red (test passes only because the mutant fails). Not verified: on a unit.
<!-- SECTION:FINAL_SUMMARY:END -->
