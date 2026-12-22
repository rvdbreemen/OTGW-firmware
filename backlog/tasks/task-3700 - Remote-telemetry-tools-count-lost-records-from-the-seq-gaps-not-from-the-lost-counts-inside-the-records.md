---
id: TASK-3700
title: >-
  Remote telemetry tools: count lost records from the seq gaps, not from the
  lost counts inside the records
status: To Do
assignee: []
created_date: '2026-12-22T06:04:45Z'
labels:
  - telemetry
  - tooling
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 3677000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found on 2026-12-22 with tests/test_rtel_ring_eviction_chain_3217.py (TASK-3217). A record names the losses just before it (SEC_LOST). When that record is lost too, its count goes with it: in the test 41 records were lost and the counts that arrived add up to 21. The missing seq numbers within one boot (seq >> 20) give 41. Three readers are affected. (1) tools/remote-telemetry/decode_all.py and .claude/skills/dl-remote-telemetry/scripts/dl_telemetry.py add up the counts. (2) tools/remote-telemetry/proof_run.py passes on 0 lost items and records alone. (3) The dashboard (repo OTGW-dashboard) looks for missing seq only inside one hour of server receive time, so a gap between two hours is not counted. No firmware change. Not for 2.0.0. The dashboard part is for dashboard-builder.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 decode_all.py and dl_telemetry.py report the number of missing seq numbers within one boot. The sum of the counts in the records is labelled as a number that can be too low. A test in which a record that names a loss is lost itself is red on the old code (21 instead of 41, or the same case in small) and green on the new code; a restart between two records counts as 0 missing
- [ ] #2 proof_run.py fails when seq numbers are missing within one boot, also when the unit reports 0 lost. A test with a gap and 0 lost in the records is red on the old code and green on the new code
- [ ] #3 The dashboard counts a gap between two hours of the same boot once. A test in which the last record before the gap and the first one after it arrive in different hours is red on the old code and green on the new code; a restart between the two hours counts as 0; docs/api.md describes the rule
<!-- AC:END -->
