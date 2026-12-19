---
id: TASK-3598
title: 'fix(tooling): dl_telemetry retries the batches route on 502/503/504'
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-19T20:25:18Z'
updated_date: '2026-12-19T20:28:01Z'
labels:
  - tooling
dependencies: []
priority: medium
ordinal: 3596000
---

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A test shows red on the old script and green on the fix (502 twice then 200 passes; 502 forever refuses after 6 requests; strict stops at the first 502; 404 not retried)
- [x] #2 A note says what was and was not verified
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Verified: new tests in TierBPrime. RED on the old script (3 failed, 3 passed: 502-then-200, 503/504 retry, 502-forever; strict and 404 already passed). GREEN after the fix: tests/test_dl_remote_telemetry.py 37 passed. python evaluate.py --quick: 0 failed, 1 warning (not compared with a clean HEAD worktree here).

Not verified: the real proxy and a real stalled route were not exercised; only the local RouteMock fake and a patched http_get timeout. No bench or live telemetry run.
<!-- SECTION:NOTES:END -->
