---
id: TASK-3318
title: >-
  Host test test_stream_real_cbuf still assumes the old 4096 B otmonitor
  presize: fails on origin/dev since TASK-3104d (presize 2048)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-07T10:27:01Z'
updated_date: '2026-12-10T19:37:52Z'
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
- [x] #1 The test is green on the current code with a fixture body of the measured real size (about 1.7 KB) and a stuck-state block below presize + headroom
- [x] #2 A mutant (presize raised to 4096 or the headroom check removed) turns the test red
- [x] #3 Reproduction and the red run on 46af8c830 recorded in the notes
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 11:3x (otgw-dev): side note from the baseline work: tests/test_buildledger.py::test_the_hook_line_passes_the_publish_check does not isolate itself from OTGW_BUILD_LEDGER=0 (build.py:2157 returns early, no 'build' line is written): it went red only because the author's shell had that variable set (same class as TASK-3176 in the KennisBank); green without it ('Ran 11 tests OK' on origin/dev). No separate task, coordinator 11:29.

2026-12-07 12:0x (otgw-dev), FIX test-only (test/host/test_stream_real_cbuf.cpp), evidence: RED on origin/dev (release commit 46af8c830, clean worktree, reproduction 'python test/host/test_stream_real_cbuf.py'): 'FAILED (5 failure(s))', RESULT: FAIL: creates 12617 over 50 polls, 462 distinct ring sizes, peak 9187 B, maxblk 7668 -> 2048 B (OTGW-field-data/_comms: run printed in the session). Cause: fixture body 3061 B (38 fields) for the 4096 B presize; real otmonitor body 1665-1705 B (kRestPresize note, TASK-3104d) and the presize is taken from a block of 2048 + REST_PRESIZE_HEADROOM 4096 = 6144 B. Fix: OTM_FIELDS = 21 (body 1681 B), stuck-state check at maxblk 6000 -> default 1460 B and at 7668 -> the presize 2048 B (chosen on purpose), old-path staircase check 'dozens' (58 ring creates for the 1.7 KB body, was 'hundreds' (398) for 3 KB). GREEN: 'ALL PASSED (0 failure(s))', RESULT: PASS, and with OTGW_NO_PRESIZE=1 the run FAILS as required (4 failures: 2900 creates over 50 polls, 2850 temp copies, 107 distinct sizes, peak 5039 > 1460) = 'PASS: green with the presize, red without it'. MUTANT (AC2): removing the headroom rule in restChooseStreamSize (webServerCompat.h, temporary, reverted with git checkout) turns the 6000 B check red ('maxblk 6000 -> 2048 B'). No src change.

2026-12-10 backlog audit: all 3 ACs were ticked; fix on origin/dev (8286de3dd test follows the 2048 B presize), first in beta.581 (git tag --contains).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All three ACs ticked: test_stream_real_cbuf green with a fixture body of the measured size (about 1.7 KB), a mutant (presize 4096 or headroom check removed) turns it red, and the red run on 46af8c830 is recorded in the notes. Test-only change on dev in 8286de3dd, first in v2.0.0-beta.581. Nothing open, nothing forced.
<!-- SECTION:FINAL_SUMMARY:END -->
