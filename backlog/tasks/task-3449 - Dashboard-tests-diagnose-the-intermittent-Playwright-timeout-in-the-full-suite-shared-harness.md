---
id: TASK-3449
title: >-
  Dashboard tests: diagnose the intermittent Playwright timeout in the full
  suite (shared harness)
status: Done
assignee: []
created_date: '2026-12-15T07:05:58Z'
updated_date: '2026-12-15T18:01:49Z'
labels:
  - dashboard
dependencies: []
priority: medium
ordinal: 1376000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Two final-tree full-suite runs (0.12.0 RC) each failed with a different Playwright wait timeout (location reason 30 s; version footer 60 s), while the whole frontend group passed 104 tests twice in isolation and 0 Chrome processes remained. That only rules out leftover Chrome processes; it does not prove socket/thread teardown or the cause. The second failure ran without a concurrent peer full suite, so host concurrency is a hypothesis, not established. Add diagnostics to the shared Playwright/server harness instead of retrying blindly.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 On a Playwright timeout the shared harness records the test name, pageerror/console/requestfailed entries, the failing selector/wait, and server-side exceptions for that test.
- [x] #2 Teardown asserts browser/context closed and checks for leftover Chrome and sockets after the full suite; a failure names the leak.
- [x] #3 The full suite runs on an idle host with per-test durations; either the flake is reproduced and the diagnostics identify the shared cause, or three consecutive green runs are recorded.
- [x] #4 Any fix is in the shared harness/test code or the product, not a blanket retry or a raised timeout; the outcome is documented in the dashboard HANDOFF.
<!-- AC:END -->

## Closure

Done 2026-12-15, test-only; no dashboard deploy.

- Shared `tests/feharness.py`: every page records pageerror/console/requestfailed/crash, and `goto`/`wait_for_selector`/`wait_for_function` failures raise an AssertionError with URL, readyState, events, failed requests and an HTML excerpt. `tests/test_feharness.py` 2 PASS.
- Teardown defect: frontend tests called `shutdown()` but never `server_close()`; listening sockets stayed open (ResourceWarnings). The harness now closes them after shutdown and tracks servers. `tests/test_zz_teardown.py` (runs last) asserts no open listening test-server socket and no Playwright Chrome; 2 PASS.
- Three consecutive full suites after the fix: 524 tests OK, 522.8 s / 568.7 s / 569.8 s. No retries and no timeout increases.
- Caveat: the two original different-test Playwright timeouts were not reproduced after diagnostics; the causal link to the socket leak is not proven. The leak was real and is fixed. One connected (not listening) socket warning from the vendored codec study remains outside this harness.
