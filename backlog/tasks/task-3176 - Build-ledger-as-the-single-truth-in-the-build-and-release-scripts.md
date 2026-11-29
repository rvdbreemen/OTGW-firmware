---
id: TASK-3176
title: Build ledger as the single truth in the build and release scripts
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-29T08:58:00Z'
updated_date: '2026-11-29T09:06:00Z'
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
<!-- SECTION:NOTES:END -->
