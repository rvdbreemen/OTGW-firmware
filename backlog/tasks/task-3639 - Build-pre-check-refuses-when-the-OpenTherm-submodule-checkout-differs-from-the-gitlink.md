---
id: TASK-3639
title: >-
  Build pre-check refuses when the OpenTherm submodule checkout differs from the
  gitlink
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T11:44:20Z'
updated_date: '2026-12-21T12:49:36Z'
labels:
  - tooling
  - build
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 3631000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
On 2026-12-21 two worktrees had src/libraries/OpenTherm checked out at 51aa68e while HEAD recorded e150abf (TASK-3620); a build there would ship the old library under the new githash. otgw-docs caught it by hand before the beta.694 build. Coordinator order 2026-12-21: a pre-check in the build entry (build.py through build.bat/build.sh) that compares the submodule HEAD with git ls-tree HEAD and refuses with the fix command (git submodule update -- src/libraries/OpenTherm).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The build refuses with a one-line reason and the fix command when a submodule checkout differs from its gitlink; shown red on a planted mismatch
- [x] #2 A matching checkout builds as before, and the check prints one line on pass
- [x] #3 No false refusal for the register submodule docs/sat/decisions, which is not built
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented 2026-12-21 by otgw-docs, design OK by the coordinator the same day: scripts/submodule_check.check_drift(root, BUILD), called by build.py main() right after check() and before the build lock; not called by scripts/run_tests.py. Per BUILD submodule (OpenTherm, SimpleTelnet) it compares git ls-tree HEAD <path> with the checkout's HEAD and runs git status --porcelain --untracked-files=no. Read-only, never checks anything out. One line on pass, on skip (not a git checkout) and on refusal (exit 2). The refusal names both commits, which commit HEAD is, and the fix for the drifted path only. A lane that commits the gitlink passes. OTGW_SUBMODULE_DRIFT_OK=<reason> continues with a WARNING line; an empty reason refuses. A submodule that is not initialised is left to check() and its TASK-1725 message. Guides: docs/guides/agent-build-and-bench.md and docs/guides/worktrees.md.

Evidence. New tests/test_submodule_drift.py (11 tests, a throw-away superproject with a library submodule): RED on the old submodule_check.py 10 errors (no check_drift), the BUILD-set pin passed; GREEN 11 passed. tests/test_submodule_check.py still OK. Mutants, each red: no commit compare (3 failed), dirty ignored (1), blank reason accepted (1), checkout in place of refuse (3); the file was restored byte for byte (cmp). Real case in this worktree: dev HEAD prints 'submodules: OpenTherm e150abf, SimpleTelnet a1067d4 match HEAD 64a29103b' rc 0; with OpenTherm checked out at 51aa68e it prints 'REFUSED: src/libraries/OpenTherm is checked out at 51aa68e but HEAD 64a29103b records e150abf. Fix: git submodule update -- ...' rc 2; with the opt-out a WARNING line, rc 0; after git submodule update the pass line again.

AC2 open: no firmware build was run (no build slot, coordinator's order 2026-12-21); the build.py call order is pinned by test_k and check_drift was run by hand on the real tree. Field evidence: the next real build on dev (otgw-dev-2, U3b) quotes its 'submodules: ... match HEAD' line; then AC2 is ticked and the task closes. AC3: test_j pins BUILD to OpenTherm and SimpleTelnet, so docs/sat/decisions is never examined; its dirty pointer in this worktree did not change the result above.

Follow-up 2026-12-21 (coordinator's review of 173122112): for modified tracked files the refusal no longer prints 'git submodule update', which keeps local edits; it prints 'git -C <path> status, then restore or commit the edits'. test_c extended: RED on 173122112 (1 failed), GREEN 11 passed; test_submodule_check OK; the real tree still prints the pass line.

AC2 finding 2026-12-21: otgw-dev-2's build of 74f83da2c printed 'submodules: OpenTherm e150abf, SimpleTelnet a1067d4 match HEAD 74f83da2c' on the console and ended esp32-combo SUCCESS, but his log wt-dev2-3516b/build/logs/build-20261221-131357.log does not hold the line: build.py opens the log at start_build_log() after the build lock, and check_drift ran before the lock. The WARNING line of the opt-out would have missed the log as well, against the design and the guides.

Fix (coordinator's OK 2026-12-21): check_drift(..., echo=False) returns the pass, skip or WARNING line without printing; build.py prints _drift_line right after start_build_log(). A refusal still prints to stderr and exits 2 before the lock (no build, no log). Tests: test_k (build.py passes echo=False and prints _drift_line after start_build_log) RED 1 failed, test_l (quiet mode returns the line, prints nothing) RED 1 error; GREEN 12 passed; test_submodule_check OK. Host proof of the file: build.start_build_log() on a temp dir plus the printed line gives 'in log: True'. Mutants red: build.py drops the log print (1 failed), echo ignored (1 failed); both files restored byte for byte (cmp).

AC2 stays open until the next real build's log, after this fix lands, holds the 'submodules: ... match HEAD' line; it is quoted here with its path (coordinator's condition).

AC2 closed 2026-12-21 on a real build log, read by otgw-docs: otgw-dev-2's build of ac9702012 (contains 0d667d92b, git merge-base --is-ancestor) in wt-dev2-3516b, log build/logs/build-20261221-134222.log, line 2: 'submodules: OpenTherm e150abf, SimpleTelnet a1067d4 match HEAD ac9702012'; line 222 'esp32-combo SUCCESS 00:02:54.986', line 418 'Build completed successfully!'. A matching checkout builds as before and the pass line is in the build log.

Final summary. AC1: refusal with a one-line reason and the fix, red on a planted mismatch (test_b, real case at 51aa68e rc 2). AC2: pass line in a real build log (above). AC3: test_j pins BUILD to OpenTherm and SimpleTelnet; docs/sat/decisions is never examined. Commits 173122112, 4e67215d9, 0d667d92b. Not verified: the refusing path and the opt-out WARNING in a real build (no drift on any unit's tree); both are covered by host tests on a throw-away superproject only.
<!-- SECTION:NOTES:END -->
