---
id: TASK-3598
title: 'fix(tooling): dl_telemetry retries the batches route on 502/503/504'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T20:25:18Z'
updated_date: '2026-12-19T20:28:57Z'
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

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
dl_telemetry.py retries the batches route on 502, 503, 504 and timeouts (5 retries, waits 10 20 40 60 60 s, logged without URL); strict does not retry. Landed on origin/dev as 736d7aa77. Evidence: tests/test_dl_remote_telemetry.py 37 passed (new tests red on the old script: 3 failed, green on the fix); evaluate --quick 0 failed. Not verified: against a really stalled proxy (only the local fake); the timeout test was written after the red run so it was never red; tests need OTGW_DASHBOARD_APP set when run from a worktree.
<!-- SECTION:FINAL_SUMMARY:END -->
