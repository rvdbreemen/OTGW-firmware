---
id: TASK-3162
title: >-
  Test: poll-spread-hidden 'one tab ... never dispatch together' is a timing
  flake under machine load
status: Done
assignee:
  - '@otgw-webui'
created_date: '2026-11-28T18:05:00Z'
updated_date: '2026-12-07T21:01:24Z'
labels:
  - test
milestone: 2.1.0
dependencies: []
ordinal: 1200000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
tests/webui/poll-spread-hidden.test.mjs, test 'one tab: health, sat/status and weather polls never dispatch together' failed once (8.4 s into a sequential node --test run on a loaded laptop, 2026-11-28 18:30, beta.496 landing gates, tree bed63a361) and passed 5/5 when the file ran alone (38 s). The data/ and src/ diff to the benched 313c4ba is empty, so the app code did not change. Only one occurrence: this is a suspicion of load-dependent real-time waits in the test, not a proven cause. Next: run the file in a loop under load (and with a stress process) to reproduce, then replace wall-clock waits with a fake clock or a generous bound if the cause is timing.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The flake is reproduced (or shown not to reproduce in N runs under load, N stated) with the exact command and result
- [x] #2 If timing is the cause: the test no longer depends on real-time waits, red-then-green shown
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-28 otgw-dev evidence (no code changed). FACT: 1 red in a sequential node --test run on a loaded laptop (8.4 s into the test, CPU 80-100 % from other sessions); the same file alone passed 5/5; data/ and src/ diff to the benched 313c4ba empty. FACT (test source): the first test runs the real v2.js in headless Chrome with every page timer 50x faster (SCALE = 50, poll-spread-hidden.test.mjs:21) and asserts that health, sat/status and weather dispatches are >= 2500 ms VIRTUAL apart = 50 ms REAL (:64-67); the design spacing is 7.5 s virtual = 150 ms real. A main-thread stall of the headless page longer than ~100 ms (load, GC, a busy Windows scheduler: the file itself says at :82-83 that Windows timer granularity is ~15.6 ms and drifts phases at scale 50, which is why the two-tab test already uses scale 10) delivers timers back to back and makes two dispatches fall inside 50 ms real: the assert fails although the app spacing is fine. The count asserts (health >= 6 in 150 s virtual = 3 s real) are also load sensitive. READING (not proven, n=1 red): timing flake of the test, not an app defect. Bounded fix idea (one line, not applied): run test 1 with scale 10 like test 2 (instrument(undefined, 10) and sleep(150000 / 10 + 1500)): the 2.5 s virtual gap becomes 250 ms real, the test takes ~16.5 s instead of ~4.5 s. Alternative: stamp the SCHEDULED virtual time of each timer instead of the dispatch time. Retry-with-reason (only if a reproduction shows it): rerun once and log both outcomes. Reproduction still to do (poc-dev owns the evidence per the coordinator): run the file 10x with a CPU stress process; if it never reds under load, close as not reproducible. Not a flip gate (coordinator default: no, if proven timing).

2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

2026-12-07 otgw-webui. CAUSE (read in the test, reproduced): the old test stamped a poll with the time the browser DELIVERED it (performance.now at fetch, scale 50) and demanded >= 50 ms real between health, sat/status and weather. A page-thread stall delivers due timers back to back, so two polls scheduled 7.5 s virtual apart fall inside a few ms real: red, app spacing unchanged. REPRODUCTION without machine load: a forced stall (page thread blocked 350 ms in every 1000 ms, injected by the new instrument(random, scale, stallMs)). Command: node --test --test-name-pattern='one tab' on a scratch copy of the OLD test with the stall: 3 of 3 red ('health and sat/status 475 / 490 / 460 ms apart', = ~9 ms real); the same old test without stall: 2 of 2 green. The natural failure of 2026-11-28 (n=1) was not seen again; the forced stall is the faithful stand-in. FIX (tests/webui/poll-spread-hidden.test.mjs only): the instrument now wraps the REAL setTimeout/setInterval calls of v2.js and stamps each fetch with the virtual time its timer was scheduled for (registration time, or the scheduled time of the timer that registered it, plus the delay argument; interval tick n = start + n*period); delivery jitter drops out, a poller whose offset or period v2.js changes does not. Only timer-dispatched requests count as periodic polls (an event-driven health or sat/status request has no schedule and is not a poll). The poll-count wait is bounded (up to 20 s real) instead of one fixed sleep. The 2.5 s virtual floor is unchanged. A second test runs the same check under the forced stall. NEW test file: 6 of 6 green, 3 runs in a row. MUTANTS (copy of data/ with an edited v2.js via OTGW_DATA_DIR, both one-tab tests, 8 of 8 red): sat/status same phase as health (40 / 50 ms apart); weather on the health timer (30 / 45 ms); sat/status offset constant 7500 -> 1250 in v2.js (1295 / 1340 ms apart); health period constant 15000 -> 7500 in v2.js (40 / 55 ms). The scheduled times come from v2.js timer arguments, not from a table in the test. NOT verified: the other five tests of the file are unchanged and were only re-run (green); no 10x stress-process run (the forced stall replaces it); no device.

COVERAGE (scope of the fix, not a defect): only timer-dispatched requests count as periodic polls. An event-driven duplicate (an extra health or sat/status request with the same endpoint that follows an event, a retry or a reconnect, with no timer behind it) is NOT seen by this test; it neither passes nor fails it. Such a duplicate would have to be caught by a separate test of the event paths. Observed in the stalled runs: health and sat/status requests off the 15 s / 30 s grid (about 50 s apart) were event-driven and are now excluded from the gap check, as they have no schedule.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
2026-12-07 otgw-webui. Pushed f1d3f7fae on origin/dev: tests/webui/poll-spread-hidden.test.mjs + task file; no src, no bump, no build. CAUSE: the old test stamped the DELIVERY time of a poll; a page-thread stall delivers due timers back to back, so polls scheduled 7.5 s virtual apart looked ~9 ms real apart. REPRODUCTION (forced stall, 350 ms blocked per second, no machine load): old test logic 3/3 red (475 / 490 / 460 ms apart), same old test without stall 2/2 green. FIX: the instrument wraps the real setTimeout/setInterval calls of v2.js and stamps each fetch with the virtual time its timer was scheduled for; the 2.5 s virtual floor is unchanged; the poll-count wait is bounded instead of one fixed sleep; a second test runs the check under the forced stall. Whole file after rebase on 835e54c03: 6/6 green (3 runs in a row before the rebase, 1 after). MUTANTS (v2.js copy via OTGW_DATA_DIR, both one-tab tests, 8/8 red): sat/status in health's phase (40 / 50 ms apart), weather on the health timer (30 / 45), sat offset constant 7500 -> 1250 (1295 / 1340), health period constant 15000 -> 7500 (40 / 55). Coverage limit: only timer-dispatched requests count as polls; an event-driven duplicate of the same endpoint is not seen by this test (coverage, not a defect). NOT verified: no 10x run under a stress process (the forced stall replaces it), the natural flake of 2026-11-28 was not seen again, other tests/webui files not re-swept, no device.
<!-- SECTION:FINAL_SUMMARY:END -->
