---
id: TASK-3306
title: >-
  pre-push hook: refuse a pushed range where a src commit has no own
  _VERSION_PRERELEASE bump; remove the bypass hint from the pre-commit rejection
  text
status: Done
assignee:
  - '@otgw-architect'
created_date: '2026-12-07T06:13:49Z'
updated_date: '2026-12-07T14:47:38Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1277000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the daily retro 2026-12-07 finding 1 (OTGW-field-data/_retro/2026-12-07.md). Five src commits reached origin/dev without their own _VERSION_PRERELEASE bump: e08985e2a, 576b9846f, 598274e45, a75b33106, 90b748952. .githooks/pre-push has no bump check; the check lives only in .githooks/pre-commit, and a rebase runs no commit hooks, so a restack that drops bumps reaches dev unnoticed. The pre-commit rejection text also advertises the bypass OTGW_BUMP_HOOK_DISABLE=1. Robert chose 'per commit, pre-push check' on 2026-12-07 (interactive). Scope: hook scripts only, no firmware change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 pre-push checks every commit in the pushed range that touches src/OTGW-firmware or src/libraries (not only version.h and version.hash) for its own +#define _VERSION_PRERELEASE line and refuses the push with the commit list when one is missing
- [x] #2 Red on the five commits e08985e2a 576b9846f 598274e45 a75b33106 90b748952, green on the seven src commits of the same window that carry a bump, and red on a copy of the old pre-push (evidence quoted in the task notes)
- [x] #3 The pre-commit rejection text no longer names the bypass variable; the variable keeps working for the maintainer
- [x] #4 A docs-only push and a push of a commit without src changes pass unchanged
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. New scripts/check_prerelease_bump.py: --pre-push reads the ref lines from stdin (same base rule as check_backlog_task_ids.py: remote sha when known, else merge-base with origin/dev); --range A..B for tests. For every non-merge commit in the range that changes a file under src/OTGW-firmware/ or src/libraries/ other than src/OTGW-firmware/version.h and src/OTGW-firmware/data/version.hash, the commit's own diff of version.h must add a #define _VERSION_PRERELEASE line; else the push is refused with the list of commits. 2. .githooks/pre-push reads stdin once and feeds both checks (task id, bump); each keeps its own disable variable; OTGW_BUMP_HOOK_DISABLE=1 also skips the new check (maintainer only) but no rejection text names it. 3. .githooks/pre-commit: rejection text drops the bypass line; header comment marks the variable maintainer-only. 4. tests/test_prepush_bump_check.py: synthetic temp repo (src commit without bump red, with bump green, docs-only green, non-src green, version.hash-only green, merge skipped) plus the real commits: the five red, the seven of the retro window green, the window via the old pre-push copy (git show of the old hook) exit 0 = misses them. Tested only in temp repos and with the script directly, never by installing into the shared .git/hooks. No firmware change.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 15:2x otgw-architect. Built: scripts/check_prerelease_bump.py (new), .githooks/pre-push (reads stdin once, runs task-id check then bump check, each with its own variable), .githooks/pre-commit (bypass line removed from the rejection text; header marks OTGW_BUMP_HOOK_DISABLE maintainer only), .githooks/README.md and docs/guides/versioning-policy.md (pre-push rule described), tests/test_prepush_bump_check.py (15 tests, runs the REAL hooks in scratch repos; PREPUSH_HOOK/PRECOMMIT_HOOK point it at another copy). Nothing installed in a shared .git/hooks; no push made.

Scope choices (from the review before coding): (1) commits checked = rev-list --no-merges <pushed tip> --not <remote old tip if known> origin/dev, so commits already on dev never block a rebased lane (test test_commits_already_on_origin_dev_do_not_block_a_rebased_lane; mutant that drops origin/dev from the exclusion turns it red, restored code green). (2) Branches only: main, release/* and tags are skipped, because the stable flow commits the prerelease define commented out on release/2.x (.claude/skills/release-2x/SKILL.md:122-139). (3) Trigger = --diff-filter=ACMR under src/OTGW-firmware/ or src/libraries/ (same filter as pre-commit, submodule pointers count), minus version.h and data/version.hash; bump = the commit's own diff of version.h adds '#define _VERSION_PRERELEASE '. (4) OTGW_BUMP_HOOK_DISABLE=1 also skips the push check (maintainer only, AC3); not named in any rejection text.

AC2 evidence, REAL hook (.githooks/pre-push) in a --shared scratch clone, origin/dev set to c^ per commit, stdin 'refs/heads/dev <c> refs/heads/dev <c^>': new hook rc=1 on e08985e2a 576b9846f 598274e45 a75b33106 90b748952; rc=0 on the seven bumped src commits of the retro window c501c7ed1 711c0c13b cfbf2f72c dc7b13191 469603ef3 ff4058289 723d35498. Copy of the old hook (git show origin/dev:.githooks/pre-push, origin/dev a9ec0ed19) rc=0 on all twelve, so it misses the five. Sample refusal on e08985e2a names the commit and src/OTGW-firmware/data/v2.css. Script: scratchpad t3306/run12.sh.

Tests: python tests/test_prepush_bump_check.py -v: 15/15 OK on the new hooks (incl. docs-only push, non-src push, version.hash alone, deletion only, release/main/tag/delete refs, merge commit, new branch vs origin/dev, maintainer variable, pre-commit text without the variable, variable still skips pre-commit). Same file against the old hooks (PREPUSH_HOOK/PRECOMMIT_HOOK = origin/dev copies): 5 FAIL, exactly the refusal cases (src without bump, library without bump, later bump not covering earlier commit, new branch, rejection text names the variable). Existing hook tests still OK: test_backlog_prepush_task_id.py 6 OK, test_commit_msg_hook_text.py OK.

OPEN for the coordinator/Robert: docs/guides/versioning-policy.md:42 allows OTGW_BUMP_HOOK_DISABLE=1 for one ledger-named commit on a lane that already carries its single bump. That commit is now also refused at push unless the pusher sets the maintainer-only variable on git push. Not changed by this task; needs a decision (keep the push refusal, or allow it with an explicit ledger-named exception).

Gates 2026-12-07 15:4x in the lane: python scripts/run_tests.py: files 514, passed 512, failed 0, skipped 2 (tests/test_prepush_bump_check.py PASS, 15 tests). python evaluate.py --quick: 111 checks, 104 passed, 0 warnings, 0 failed, 7 info. No src change, no build needed.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: scripts/check_prerelease_bump.py --pre-push, called from .githooks/pre-push, checks every non-merge pushed commit not yet on origin/dev or the remote's old tip that adds/copies/modifies/renames a path under src/OTGW-firmware or src/libraries (version.h and data/version.hash alone excluded) for its own '+#define _VERSION_PRERELEASE' line and refuses with the commit list and paths. Branches only; main, release/* and tags skipped. AC2: real hook in a scratch clone, rc=1 on e08985e2a 576b9846f 598274e45 a75b33106 90b748952, rc=0 on c501c7ed1 711c0c13b cfbf2f72c dc7b13191 469603ef3 ff4058289 723d35498; the old pre-push copy rc=0 on all twelve (notes). AC3: pre-commit rejection no longer prints the bypass line; tests test_rejection_does_not_name_the_bypass_variable (red on the old pre-commit, green now) and test_variable_still_skips_the_bump_check. AC4: test_docs_only_push_passes, test_non_src_push_passes, test_version_files_alone_do_not_trigger green. Gates: run_tests 512 passed 0 failed; evaluate --quick 0 FAIL 0 WARN. Not verified: a real git push through the new hook (happens at the slot push). Follow-up for Robert: versioning-policy.md:42 ledger-named bypass commit is now refused at push (notes).
<!-- SECTION:FINAL_SUMMARY:END -->
