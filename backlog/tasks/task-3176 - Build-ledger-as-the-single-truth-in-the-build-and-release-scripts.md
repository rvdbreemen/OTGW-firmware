---
id: TASK-3176
title: Build ledger as the single truth in the build and release scripts
status: Done
assignee:
  - '@claude'
created_date: '2026-11-29T08:58:00Z'
updated_date: '2026-12-02T05:21:00Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
ordinal: 1208000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 29 Nov 09:52: skills, workflows and build scripts use the per-build ledger (OTGW-field-data/_builds/<version>.md) as the single truth; ledgers stay a week after publish, then are archived. Scope here = scripts: scripts/buildledger.py (add/open/check/archive), build.py appends one build line after a successful build, beta_publish.py gates on check --for publish and appends publish lines, discord-post-build.sh appends a publish line, tools/buildtrack.py becomes a shim. Skills and guides are otgw-docs' part.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 scripts/buildledger.py (stdlib only) has add, open, check --for publish and archive --days 7 --dry-run, ledger dir from OTGW_BUILD_LEDGER_DIR or the sibling OTGW-field-data/_builds
- [x] #2 build.py appends ONE build line after a SUCCESSFUL build (version, githash, sha256 prefix 12 of .ino.bin/.littlefs.bin/flash zip, sizes, size-gate %), best effort, never fails or slows the build, OTGW_BUILD_LEDGER=0 disables, no ledger = skip silently
- [x] #3 beta_publish.py runs check --for publish as a gate and appends publish lines (DRAFT created / PUBLISHED with the release URL); discord-post-build.sh appends a publish line with the post message id
- [x] #4 tests/test_buildledger.py on the real code in a tmp dir: check red on an empty ledger and green with the required lines; archive moves an 8-day-old PUBLISHED ledger and leaves a 6-day-old one
- [x] #5 python evaluate.py --quick shows no new FAIL; tools/buildtrack.py still works as a shim
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-29 10:0x (otgw-poc-dev, branch lane-poc-ledger on origin/dev a948212a4): scripts/buildledger.py (stdlib only; add/open/check --for publish/archive --days N --dry-run; dir = env OTGW_BUILD_LEDGER_DIR or ../OTGW-field-data/_builds). build.py append_build_ledger() after the success banner (one build line per target: githash, sha256 prefix 12 + size of .ino.bin/.littlefs.bin/flash zip, size gate % of the app slot; swallows errors with one warning; OTGW_BUILD_LEDGER=0 off; no ledger = silent skip). beta_publish.py: check --for publish as a gate before the dry-run gate, publish lines 'DRAFT created' and 'PUBLISHED' with the release URL. discord-post-build.sh: publish line with the Discord message id. tools/buildtrack.py is a shim to scripts/buildledger.py add (fallback to the old append). EVIDENCE: tests/test_buildledger.py Ran 7 tests OK; same file against a stub of the old state: FAILED (failures=6, errors=1); old build.py has 0 append_build_ledger; python evaluate.py --quick Failed 0 health 100 %; bash -n discord-post-build.sh ok; ast.parse build.py and beta_publish.py ok. NOT verified: a real build.py run writing the line (the test calls the real function on fake artifacts), a real beta_publish.py run with the gate (not run, would touch GitHub), a real discord post.

2026-11-29 10:2x follow-up after the architect's second read (_comms/task3176_second_read_2026-11-29.md, 2 MUST) and the coordinator's 10:18/10:19 notes: check_for_publish now (1) needs a githash AND a sha256 prefix as TWO different hex tokens plus the word .ino.bin (a sha alone no longer passes) and prints the exact phrase it wants; (2) the hardware leg is a 'bench' line on a unit (word unit or an ip like .63), a host 'test' or a read-only 'review' (new type) never counts; soak line on a unit or a waiver; (3) with --githash/--sha (beta_publish passes the release githash and the .ino.bin sha of the assets) the build line carries both and bench plus soak/waiver name that githash or sha prefix, so evidence of another binary does not count; (4) issue lines never block but are listed; a skipped gate in beta_publish says so; (5) the open template shows one example per type (HTML comment, never read as rows). EVIDENCE: tests/test_buildledger.py Ran 10 OK; against the previous check (HEAD scripts/buildledger.py) the same tests: failures=2 errors=3 (red, incl. the beta.504 case: bench+soak on b4467c7 and a waiver without the githash passes unbound, fails bound with 2 missing); the real beta.504 ledger passes bound to 1d0c5e459/d62621202604 (the bench-tester line 09:59 and the coordinator's lines name it); evaluate --quick Failed 0.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Commits 2c13aa132, 39a3bafd2 and c922fbdfb are ancestors of origin/dev (git merge-base --is-ancestor, 2026-12-02). Fresh runs on a tree at origin/dev: python -m pytest tests/test_buildledger.py -q gives 11 passed; python evaluate.py --quick gives 90 passed 0 failed (health 100 %); ast.parse of build.py, scripts/beta_publish.py and scripts/buildledger.py ok; bash -n scripts/discord-post-build.sh ok. AC1: scripts/buildledger.py has add, open, check --for publish (check_for_publish, line 147) and archive (line 207, --days and --dry-run), directory from env OTGW_BUILD_LEDGER_DIR (line 66) or the sibling OTGW-field-data/_builds (docstring line 14); the commands are exercised by test_buildledger.py; stdlib only is by reading the file, not by a test. AC2: build.py has append_build_ledger() (line 2036) with OTGW_BUILD_LEDGER=0 off (line 2038); the evidence is the test that calls the real function on fake artifacts (notes of 2026-11-29 10:0x). AC3: beta_publish.py loads scripts/buildledger.py, runs the gate before the dry run and says so when it is skipped (line 393); discord-post-build.sh appends a publish line (line 147 to 148). AC4: tests/test_buildledger.py runs the real code in a tmp dir; red against the old state was recorded by otgw-poc-dev on 2026-11-29 (the first version: failures 6, errors 1; after the second read: failures 2, errors 3, incl. the beta.504 case), green now with 11 tests; the 8 day against 6 day archive case is in that file. AC5: evaluate --quick 0 failed (fresh, above); the shim ~/.claude/agent-restart/tools/buildtrack.py delegates to scripts/buildledger.py and appended this session's ledger lines (for example 2026-12-02 06:07 in the beta.504 ledger). NOT verified: a real build.py run that writes the line (the test calls the function on fake artifacts), a real beta_publish.py run with the gate (it would touch GitHub; it ran against the real beta.504 ledger only through the check function, per the notes), a real Discord post with the publish line, and the red-on-old-code runs, which are recorded by otgw-poc-dev and were not repeated here.
<!-- SECTION:FINAL_SUMMARY:END -->
