---
id: TASK-3109
title: >-
  Web UI: the v2 API queue takes its in-flight limit from the device
  (rest_max_inflight, ADR-300 W1, W2, W4)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-26T20:27:00Z'
updated_date: '2026-12-06T23:32:46Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1168000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Web UI part of TASK-3104 / ADR-300 (Accepted, amends ADR-184), spec OTGW-field-data/_comms/task3104_impl_spec_adr300.md section W, from otgw-architect. v2.js keeps MAX_IN_FLIGHT 2 at start and gets window.__otgwApiQueue.setLimit(n) (integer 1..8 only, anything else ignored, pump() after raising) plus limit(). The first successful /api/v2/health answer sets the limit once from health.rest_max_inflight; a firmware without the field keeps 2. Placed in the queue wrapper itself (it sees every /api/v2/health read, also the onboarding one), not in one reader. Firmware side (field in /health, F6) is otgw-dev's and not on dev yet: the UI is coded against the missing-field case. W3 (core rule text) is done by otgw-architect. Local work until the coordinator's start signal; no push, no build before it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 W1: v2.js queue starts at 2 and has setLimit(n): integer 1..8 accepted, 0, 9, "4", null, fractions and NaN ignored, waiting requests start at once when the limit is raised
- [x] #2 W2: the first successful /api/v2/health answer sets the limit once from health.rest_max_inflight; a missing field keeps 2; the header comment cites ADR-300 and ADR-184
- [x] #3 W4: one webui test file (tests/webui/api-queue-limit-adr300.test.mjs): 2 without the field, the reported value with it, invalid values ignored, at most N in flight after setLimit(N); red on the old v2.js, green on the fix
- [ ] #4 Real device answer: after the firmware field exists, the bench-tester reads /api/v2/health and the UI queue limit on a unit (not possible before the firmware part lands)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-11-26 (host only): tests/webui/api-queue-limit-adr300.test.mjs, 9 tests, node --test: 9/9 green on the fix, 0/9 on the old v2.js (git show origin/dev:...v2.js; red because limit()/setLimit do not exist). The real queue IIFE of v2.js runs around a native-fetch stub; neighbouring tests/webui/update-check-github.test.mjs 14/14 green. Placement: in the queue wrapper (first successful /api/v2/health answer, once, also for the onboarding health read), not in fetchConn only. Limits: a 503 or a health-less answer does not settle; once settled, later values are ignored. NOT verified: the real firmware field (otgw-dev F6 not on dev), a real browser, the device. AC4 stays open until the firmware part lands.

2026-11-27 rework after the architect's corrections (adr300_spec_corrections_2026-11-27.md, W2): the limit is no longer read inside the queue wrapper. v2.js applyRestLimit(h) is called once, right after healthSeen is first set in fetchConn (reads h.rest_max_inflight from the first /api/v2/health answer that carries a health object; missing field keeps 2; setLimit takes only an integer 1..8). The queue keeps setLimit()/limit(). tests/webui/api-queue-limit-adr300.test.mjs rewritten: 8 tests on the real queue and the real applyRestLimit, 8/8 green, 0/8 on origin/dev v2.js; call site pinned (one definition, one call after healthSeen = true). Contract with otgw-dev (lane/rest-presize 53cad7c09): health.rest_max_inflight integer (4 on stable, restcap override 2..8 in prerelease), absent = 2. update-check-github 14, hscroll-and-rail-2960 4, health-chain-one-in-flight 2 green. AC4 (real device answer) open until the firmware lands on a bench build.

2026-12-05 02:50 HELD, not pushed (coordinator order 02:30). Bench PARTIAL (ledger line 2026-12-05 02:26 (a)): /api/v2/health reports no rest_max_inflight on .63 or .76, limit() stays 2, max in flight 2, so AC4 (limit 4 and no REST BUSY at 4 in flight) cannot be shown. DEPENDENCY: the firmware field rest_max_inflight in /api/v2/health (ADR-300 firmware side) is not on dev; it is task-3230 / lane lane/adr300-t1 (worktree wt-adr300, 12cb3980b). Web side rebuilt on current dev as commit ba010e1e6 on lane/ba-3109 (beta.552, api-queue-limit-adr300 8/8, v2-undefined-names 2/2). Push only after the firmware field lands on dev and the bench-tester reads it from a unit. Also seen on the bench: 503 at <=2 in flight (device own load), not a queue fault.

2026-12-05 05:5x web side IMPLEMENTED BY TASK-3230 (60fafc575, 00f366d9e), not by this lane. On origin/dev 800ddec9a: src/OTGW-firmware/data/v2.js:55 setLimit(n) (integer 1..8 only), :92 limit() on window.__otgwApiQueue, :2475 applyRestLimit(h), called at :4254 in fetchConn on every /api/v2/health answer (ADR-300 B2). Tests on 800ddec9a: tests/webui/api-queue-limit-adr300.test.mjs 9/9, tests/webui/v2-undefined-names.test.mjs 2/2 (host only). ACs 1 to 3 are met by that code. This lane settled the limit once from the first answer; B2 follows every answer (4, then 1, then 4), so pushing the lane would regress B2: not pushed. Superseded local commits, deleted with the lane: ba010e1e6 (web side, beta.552) and fa621d034 (notes).

AC4 stays OPEN for the bench-tester (ticks it only if he judges it met). Already shown by the build #6 bench: health rule 40/40, no request above the page limit in 306, .63 page 503 on 2 to 4 of about 37. NOT shown: 4 in flight without REST BUSY is not met below about 22.5 KB free (the device refuses on maxblock<8192 and the low-heap guards); .76 never reached the low branch; 4 simultaneous tabs untested; no real-browser check by me.

Bench #6 (bench-tester) on build 557+c4461e3: .63 health rest_max_inflight 4 x19 and 1 x1 over 20 samples, .76 4 x20; the page queue limit() read 1 at the end of every .63 run (health said 1 at load time in the runs that read it, 22 of 22 health answers seen by the page) and 4 on .76 (page max in flight 3). 306 of 306 .63 requests sent at or below the page limit. AC4 stays open as ordered (limit under 4 simultaneous tabs not tested). Evidence: OTGW-field-data/bench-{63,76}/2026-12-05_557_c4461e3/.

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC4 NOT ticked here: a bench AC, left to otgw-bench-tester (candidate evidence: Firmware field exists at origin/dev: src/OTGW-firmware/restAPI.ino:3910 je.field(F("rest_max_inflight"), (uint32_t)restAdvertisedInflight()); UI side v2.js:2475-2477 applyRestLimit(h) -> __otgwApiQueue.setLimit(h.rest_max_inflight), called at v2.js:4254. Bench-tester ledger OTGW-field-data/_builds/2.0.0-beta.555+9e97897.md:32 (2026-12-05 03:49, bench-tester, bench): "(1) health rest_max_inflight=4)
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 60fafc575 (TASK-3230) on dev, tag v2.0.0-beta.558; ADR-300/325; v2.js applyRestLimit; bench #6 notes Commits: 60fafc575, 00f366d9e. Earliest beta tag: v2.0.0-beta.558. Reason: Goal implemented and merged via TASK-3230; AC1-3 ticked, AC4 shown by bench #6 except the optional 4-tab test. Note: notes say AC4 left open by order, so confidence is medium. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: Bench-tester to tick AC4; optional 4-tab test.
<!-- SECTION:FINAL_SUMMARY:END -->
