---
id: TASK-3161
title: >-
  Test: ws-silence-watchdog.test.mjs is red since the TASK-3124 reconnect
  backoff (test harness no longer sees the onclose reconnect)
status: Done
assignee: []
created_date: '2026-11-28T18:00:00Z'
updated_date: '2026-11-28T21:15:00Z'
labels:
  - test
milestone: 2.0.0
dependencies: []
ordinal: 1199000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tests/webui/ws-silence-watchdog.test.mjs 'an open socket that stays silent past the limit is closed' fails on origin/dev: s.closed is 1 but h.reconnects() is 0, expected 1. Cause (read from the code, not yet fixed): TASK-3124 (7d2063993) changed v2.js ws.onclose to wsHandleClose(Date.now()) with backoff and jitter, so the fake clock no longer fires an immediate reconnect that the harness counts. The watchdog code itself (WS_SILENCE_MS 90000, TASK-3017) is right and the other three tests of the file pass. Decide: update the harness to advance the clock past the backoff delay, or assert the scheduled reconnect through wsHandleClose. Red on clean origin/dev, seen 2026-11-28 in the beta.496 landing gates, known-red list.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The test fails on origin/dev before the change and passes after it, same assertion intent (a silent socket is closed and a reconnect gets scheduled)
- [x] #2 tests/webui set shows no other red from this file
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-28 otgw-dev: cause confirmed: ws.onclose calls wsHandleClose() since TASK-3124 (7d2063993); the harness did not define it, the ReferenceError thrown inside ws.close() was swallowed by wsWatchdogTick's try/catch, reconnects() stayed 0. Fix = tests/webui/ws-silence-watchdog.test.mjs only: the harness now extracts the real wsHandleClose, seedThrottled and their state/constants (WS_BACKOFF_S line, wsAttempt line) from v2.js; scheduleReconnect stays a counting stub, renderConnDetail a no-op. v2.js and WS_SILENCE_MS 90000 unchanged. Evidence: before the change 'onclose scheduled the reconnect' actual 0 expected 1 (3 of 4 passed); after: node --test --test-concurrency=1 tests/webui/ws-silence-watchdog.test.mjs = 4 pass, 0 fail; against the pre-TASK-3017 v2.js (56dd422c0~1) all 4 fail ('WS_SILENCE_MS not found'), so the file still catches the missing watchdog. Only that file was run (no full web UI set, CPU headroom). Local commit in wt-d3-satcomb, not pushed (freeze).
<!-- SECTION:NOTES:END -->
