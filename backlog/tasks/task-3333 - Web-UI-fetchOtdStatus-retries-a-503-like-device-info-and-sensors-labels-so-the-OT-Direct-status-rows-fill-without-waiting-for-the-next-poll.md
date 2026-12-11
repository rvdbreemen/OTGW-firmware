---
id: TASK-3333
title: >-
  Web UI: fetchOtdStatus retries a 503 like device/info and sensors/labels, so
  the OT-Direct status rows fill without waiting for the next poll
status: Done
assignee:
  - '@otgw-webui'
created_date: '2026-12-09T06:15:22Z'
updated_date: '2026-12-11T14:46:47Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1297000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-09 in the .76 503 analysis (beta.580+8f66a88): at page load the device refuses a second concurrent request when the free heap is short (ADR-300 rule, restAPI.ino:106-122), so a call that starts next to a running one gets a 503. device/info and sensors/labels go through fetchWithRetry (v2.js:112) and recover; fetchOtdStatus (v2.js:4406) is a bare fetch that treats a non-ok answer as null, so the OT-Direct status rows stay empty until the next poll. Plan: 1) red test on the real v2.html/v2.js: fake device answers otdirect/status 503 (Retry-After 1) once, then 200; assert the status rows fill without a second poll; 2) run it on current code (red); 3) fetchOtdStatus uses fetchWithRetry; 4) green, plus the other tests that touch otdirect; 5) bump-prerelease, evaluate --quick.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A test on the real v2.html/v2.js fails on current code: otdirect/status answers 503 once then 200, and the status rows stay empty
- [x] #2 Same test passes after the fix: the rows fill from the retry without a later poll
- [x] #3 A 503 that never clears still ends quietly (no exception, rows unchanged)
- [x] #4 python evaluate.py --quick shows no new FAIL; prerelease bumped with bin/bump-prerelease.sh
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-09 otgw-webui. CAUSE: fetchOtdStatus (v2.js, called from fetchConn after every health answer) used a bare fetch and treated a non-ok answer as null; a 503 from the ADR-300 memory rule (a request that starts next to a running one) left the OT-Direct status rows empty until the next 15 s poll. device/info and sensors/labels already used fetchWithRetry. FIX: one word, fetch -> fetchWithRetry (3 tries, 400/800 ms). EVIDENCE: new tests/webui/otd-status-503-retry-3333.test.mjs, 2 tests on the real v2.html/v2.js. RED on origin/dev v2.js (a9426638e): both fail, one 503 only ('the status read was repeated after the 503: 503', 'three tries then quiet: 503'). GREEN on the fix: 2/2 pass (503 then 200: rows contain GATEWAY within 8 s, no later poll; 503 always: exactly 3 tries, rows empty, no exception). Neighbours one file per call: health-chain-one-in-flight 2/2, otd-board-hints-3121 4/4, otd-hidden-in-pic-mode 2/2. python evaluate.py --quick: 104 passed, 0 warnings, 0 failed. Bump beta.580 -> beta.581 via bin/bump-prerelease.sh. NOT DONE HERE: build, bench on .76 (bench-tester through the coordinator), push (needs a slot). Related read-only analysis: the 503 itself is the firmware memory rule (restAPI.ino:106-144), handled by the coordinator with dev.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Shipped on origin/dev as 99b3dabee (stack 178e48ea2, beta.599 to 603), benched as part of build 2.0.0-beta.602+1a955d8 on unit .76 (ledger OTGW-field-data/_builds/2.0.0-beta.602+1a955d8.md, bench-tester line of 2026-12-11).
Cause: fetchOtdStatus used a bare fetch and treated a non-ok answer as null, so a 503 from the ADR-300 memory rule left the OT-Direct status rows empty until the next 15 s poll. Fix: one word in v2.js, fetch becomes fetchWithRetry (3 tries, 400/800 ms), like device/info and sensors/labels.
AC1 (red first): tests/webui/otd-status-503-retry-3333.test.mjs, 2 tests on the real v2.html and v2.js, both fail on origin/dev v2.js (a9426638e): only one 503 was seen, no repeat.
AC2: the same test on the fix passes: after a 503 then a 200 the rows contain GATEWAY within 8 s without a later poll. Hardware, forced case on .76 (the page's own first otdirect/status call answered with a synthetic 503 by a fetch wrapper, second call 0.4 s later reached the unit with 200): rows filled 2.79 s after navigation, well before the 15 s poll, 1 blocked, 1 passed, 0 exceptions.
AC3: a 503 that never clears: exactly 3 tries, rows unchanged, no exception (host test).
AC4: python evaluate.py --quick 104 passed, 0 failed at the time of the change, 105 passed, 0 failed on the pushed stack; prerelease bumped with bin/bump-prerelease.sh. Neighbours one file per call: health-chain-one-in-flight 2/2, otd-board-hints-3121 4/4, otd-hidden-in-pic-mode 2/2. Pushed stack: 32 page files, 0 fail, 0 skipped.
NOT verified: the red half on hardware (the unit serves only the new page; red on the old v2.js is the host test). The natural reboot run on .76 saw no 503 (0 of 1), so it did not exercise the retry; the 503 in the forced case is a synthetic answer made inside the page, not a unit refusal.
<!-- SECTION:FINAL_SUMMARY:END -->
