---
id: TASK-3318
title: >-
  Host test test_stream_real_cbuf still assumes the old 4096 B otmonitor
  presize: fails on origin/dev since TASK-3104d (presize 2048)
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-07T10:27:01Z'
updated_date: '2026-12-07T10:35:59Z'
labels:
  - test
  - rest
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1286000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Red on the release commit 46af8c830 (clean worktree, = origin/dev source), reproduction: python test/host/test_stream_real_cbuf.py (needs a built libdeps tree; RESULT: FAIL (exit 1), 5 failures). Cause read in the code: webServerCompat.h kRestPresize[REST_SIZE_OTMONITOR] is 2048 since TASK-3104d (real body 1665-1705 B), restChooseStreamSize(want, maxBlk, dflt) returns the presize when maxBlk >= want + REST_PRESIZE_HEADROOM (4096), i.e. from a block of 6144 B. The test (test/host/test_stream_real_cbuf.cpp) was written for the 4096 presize: (a) its fixture otmonitorWrites() produces a body that grows past 2048 (peak 9187 B, 462 distinct ring sizes over 50 polls, checks lines 154-157), (b) the 'stuck state' check at line 160 expects maxblk 7668 to keep the 1460 B default, which held for 4096 + 4096 = 8192 > 7668 but not for 2048 + 4096 = 6144 <= 7668 (it returns 2048). The firmware behaviour is the designed one after 3104d; the test follows the code, not the other way round. Fix: make the fixture body about 1.7 KB (the measured real size) and the stuck-state block 6000 B (below 2048 + 4096), keep a mutant that proves the check can fail. Owner of the original test unknown.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The test is green on the current code with a fixture body of the measured real size (about 1.7 KB) and a stuck-state block below presize + headroom
- [ ] #2 A mutant (presize raised to 4096 or the headroom check removed) turns the test red
- [ ] #3 Reproduction and the red run on 46af8c830 recorded in the notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 11:3x (otgw-dev): side note from the baseline work: tests/test_buildledger.py::test_the_hook_line_passes_the_publish_check does not isolate itself from OTGW_BUILD_LEDGER=0 (build.py:2157 returns early, no 'build' line is written): it went red only because the author's shell had that variable set (same class as TASK-3176 in the KennisBank); green without it ('Ran 11 tests OK' on origin/dev). No separate task, coordinator 11:29.
<!-- SECTION:NOTES:END -->
