---
id: TASK-3162
title: >-
  Test: poll-spread-hidden 'one tab ... never dispatch together' is a timing
  flake under machine load
status: To Do
assignee: []
created_date: '2026-11-28T18:05:00Z'
updated_date: '2026-12-05T08:10:00Z'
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
- [ ] #1 The flake is reproduced (or shown not to reproduce in N runs under load, N stated) with the exact command and result
- [ ] #2 If timing is the cause: the test no longer depends on real-time waits, red-then-green shown
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-28 otgw-dev evidence (no code changed). FACT: 1 red in a sequential node --test run on a loaded laptop (8.4 s into the test, CPU 80-100 % from other sessions); the same file alone passed 5/5; data/ and src/ diff to the benched 313c4ba empty. FACT (test source): the first test runs the real v2.js in headless Chrome with every page timer 50x faster (SCALE = 50, poll-spread-hidden.test.mjs:21) and asserts that health, sat/status and weather dispatches are >= 2500 ms VIRTUAL apart = 50 ms REAL (:64-67); the design spacing is 7.5 s virtual = 150 ms real. A main-thread stall of the headless page longer than ~100 ms (load, GC, a busy Windows scheduler: the file itself says at :82-83 that Windows timer granularity is ~15.6 ms and drifts phases at scale 50, which is why the two-tab test already uses scale 10) delivers timers back to back and makes two dispatches fall inside 50 ms real: the assert fails although the app spacing is fine. The count asserts (health >= 6 in 150 s virtual = 3 s real) are also load sensitive. READING (not proven, n=1 red): timing flake of the test, not an app defect. Bounded fix idea (one line, not applied): run test 1 with scale 10 like test 2 (instrument(undefined, 10) and sleep(150000 / 10 + 1500)): the 2.5 s virtual gap becomes 250 ms real, the test takes ~16.5 s instead of ~4.5 s. Alternative: stamp the SCHEDULED virtual time of each timer instead of the dispatch time. Retry-with-reason (only if a reproduction shows it): rerun once and log both outcomes. Reproduction still to do (poc-dev owns the evidence per the coordinator): run the file 10x with a CPU stress process; if it never reds under load, close as not reproducible. Not a flip gate (coordinator default: no, if proven timing).

2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.
<!-- SECTION:NOTES:END -->
