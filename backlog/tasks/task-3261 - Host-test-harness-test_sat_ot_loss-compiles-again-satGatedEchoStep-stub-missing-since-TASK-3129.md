---
id: TASK-3261
title: >-
  Host test harness: test_sat_ot_loss compiles again (satGatedEchoStep stub
  missing since TASK-3129)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04T19:34:00Z'
updated_date: '2026-12-04T19:46:00Z'
labels:
  - tests
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1248000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tests/test_sat_ot_loss.py fails to compile on origin/dev: error C3861 'satGatedEchoStep': identifier not found (TASK-3129 added the call in the control loop; the harness cuts the real source and has no stub). Harness only, no firmware change, no bump. Red on origin/dev, green with the stub.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 tests/test_sat_ot_loss.py is red on origin/dev (C3861 satGatedEchoStep) and green after the stub, all its tests run
- [x] #2 The other test_sat*.py harnesses that cut the control loop stay green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 20:4x otgw-dev: red on origin/dev 1da4c1440: tests/test_sat_ot_loss.py setUpClass error C3861 satGatedEchoStep (0 of 24 tests ran; OTGW-field-data/_comms/red_otloss.txt); green after the stub: 24 tests OK (green_otloss.txt). Harness only (one stub line), no src change, no bump. Other test_sat*.py harnesses: full sweep of 136 files earlier on the TASK-3260 tree, the only others not OK were test_sat_lowload_contract (timeout, see below) and two that the TASK-3260 stub already fixed. test_sat_lowload_contract: not a defect of this task.

Note: tests/test_sat_lowload_contract.py runs about 543 s (full run, rc=0, 2026-12-04); give it a timeout above 600 s, a shorter one looks like a hang.
<!-- SECTION:NOTES:END -->
