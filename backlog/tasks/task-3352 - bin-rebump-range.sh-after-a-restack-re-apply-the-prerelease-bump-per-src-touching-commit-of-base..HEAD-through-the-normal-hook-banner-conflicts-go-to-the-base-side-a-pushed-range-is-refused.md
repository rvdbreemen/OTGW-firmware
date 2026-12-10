---
id: TASK-3352
title: >-
  bin/rebump-range.sh: after a restack re-apply the prerelease bump per
  src-touching commit of base..HEAD through the normal hook, banner conflicts go
  to the base side, a pushed range is refused
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T06:06:29Z'
updated_date: '2026-12-10T06:40:14Z'
labels:
  - tooling
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1305000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Restacking a lane onto a moved origin/dev conflicts on the version churn: version.h, data/version.hash and the Version banner of every file under src/OTGW-firmware (update-all rewrites them all). Resolving those by hand dropped the own bump of each commit (7 Dec, lowheap lane: 6 commits without a bump, a rebase runs no commit hooks so nothing warned) and a whole-file --ours dropped real hunks (14 Nov). The script replays base..HEAD commit by commit on a detached HEAD that starts at the base: git cherry-pick -n -X ours (conflicting hunks go to the base side), version.h and version.hash taken whole from the base side, bin/bump-prerelease.sh when the replayed commit has real content under src/OTGW-firmware (not version.h or version.hash) or src/libraries, then git commit -C <original> through the normal hooks. Each replayed commit is compared with its original ignoring version.h, version.hash and banner lines. The branch moves only when every commit passed; the old tip stays as a backup ref. Refuses: dirty tracked tree, merge commit in the range, a base that is not an ancestor, a range that is already on a remote, OTGW_BUMP_HOOK_DISABLE=1 in the environment, core.hooksPath not .githooks. Never bypasses the hook.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Each commit of base..HEAD with real content under src/OTGW-firmware (not version.h or data/version.hash) or src/libraries carries exactly one bump of _VERSION_PRERELEASE made through the normal pre-commit hook; the numbers strictly increase from the base value; a commit without such content gets none; a commit that only holds version churn is dropped and reported
- [x] #2 Banner and version conflicts resolve to the base side per hunk, version.h and version.hash are taken whole from the base side; in a throwaway repo that replays a 4-commit restack (one src change, one second src change, one docs only, one src/libraries change) the conflict count is 0 (no unmerged path, clean tree) for both restack shapes: bumps dropped and stale bumps kept
- [x] #3 Every replayed commit is compared with its original ignoring version.h, version.hash and banner lines; any difference aborts with the diff and leaves the branch where it was; tested with a change next to the banner that -X ours would swallow
- [x] #4 Exit non-zero with nothing changed on: a range already on a remote, a dirty tracked tree, a merge commit in the range, a base that is not an ancestor of HEAD, OTGW_BUMP_HOOK_DISABLE=1 in the environment, core.hooksPath not .githooks; the script never uses --no-verify or the bump bypass
- [x] #5 Red first: the new tests fail while bin/rebump-range.sh does not exist and pass with it; a mutant without the bump step fails at the pre-commit hook and leaves the branch unchanged; evidence quoted per test in the Final Summary
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Result 7 Dec 2026 (session 10 Dec 07:40): bin/rebump-range.sh <base> and tests/test_rebump_range.py (13 tests) written, red first, green, plus three real-repo smokes. Local commit only, not pushed (the coordinator names the slot).
Design: a restack (rebase) drops or leaves stale _VERSION_PRERELEASE bumps (14 Nov and 7 Dec failure). The script replays base..HEAD on a detached HEAD: per commit cherry-pick -n -X ours, restore version.h/version.hash and banner-only src files from HEAD, classify the commit with the pre-commit hook's own path rule (src/OTGW-firmware except version.h, and src/libraries), run bin/bump-prerelease.sh for a trigger commit, then git commit -C <original> through the normal hooks. The branch moves only after every commit replayed and checked; a backup ref refs/rebump/backup/<sha9> keeps the old tip; an EXIT trap puts the branch back on any failure.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
What was built: bin/rebump-range.sh <base> (189 lines, mode 100755 like bin/bump-prerelease.sh) and tests/test_rebump_range.py (13 tests, throwaway git repos that copy the real bump script, autoinc-semver.py, the real .githooks/pre-commit and a real version.h).

AC1 (one bump per src-content commit, numbers strictly increase, no-content commits get none, a version-churn-only commit is dropped and reported): tests test_a_restack_that_dropped_every_bump_gets_its_three_bumps_back_in_order and test_a_restack_that_kept_stale_bumps_is_renumbered_strictly_increasing_from_the_base replay a 4-commit lane (a.ino, b.h, docs-only, Lib.h) onto a dev tip at beta.102: new numbers [103, 104, 104, 105] (the docs-only commit gets none), each commit's file banner equals that commit's version.h and never goes down. test_a_commit_that_only_holds_version_churn_is_dropped_and_reported: old 2 commits, new 1, number [base+1]. Real tree smoke 3 (shared clone of this repo, no remote, real hook, real bump script): a src commit without a bump on beta.581 became beta.582, 59 files (57 banners, version.h, version.hash), exit 0 after 49 s, summary line "1 bump(s), 0 dropped".
AC2 (banner/version conflicts go to the base side per hunk, version.h and version.hash whole, conflict count 0): both restack shapes end with `git ls-files -u` empty and a clean tracked tree; stale shape uses rebase -X theirs, dropped shape -X ours. Meaning of "conflict count 0": zero unmerged paths and a clean tree after the run. Real tree smoke 1: five real commits of origin/dev (ec02d3980..a16d81378, docs and tooling, none touching the trigger paths) replayed, 0 bumps, 0 dropped, same numbers, exit 0 after 132 s.
AC3 (each replayed commit compared with its original, ignoring version churn): test_a_change_next_to_the_banner_that_the_base_side_would_swallow_aborts_and_leaves_the_branch: exit non-zero, text "differs from the original", branch still at the old tip.
AC4 (refusals, nothing changed): tests for a range already on a remote ("already on a remote"), dirty tracked tree ("not clean"), merge commit ("merge"), base not an ancestor ("ancestor"), env OTGW_BUMP_HOOK_DISABLE=1, core.hooksPath not .githooks ("core.hooksPath"), a commit that edits version.h beyond its _VERSION*/_SEMVER* defines ("version.h"); test_the_script_never_bypasses_the_bump_hook checks the script text for --no-verify, an OTGW_BUMP_HOOK_DISABLE= assignment and -c core.hooksPath=.
AC5 (red first, mutant fails): script absent: `python -I tests/test_rebump_range.py` Ran 12 tests in 86.435s FAILED (failures=9, errors=3), 12 of 12 not passing; the 13th test (version.h refusal) was added after the advisor read. First green run: 13 tests, 3 failures, all one cause: the bare `#define _VERSION` line of version.h was not matched by the define pattern; fixed (pattern _(VERSION|SEMVER)(_[A-Z0-9_]+)?), second run: Ran 13 tests in 339.943s OK. Mutant test test_without_its_bump_step_the_pre_commit_hook_stops_the_replay_and_the_branch_stays (the single bump line replaced by `true`): the replay fails with "[bump]" and leaves the branch at the old tip. python evaluate.py --quick: exit 0, 111 checks, 104 passed, 0 warnings, 0 failed, 7 info.

Limits, stated plainly:
- The trigger set is the pre-commit hook's own path rule (src/OTGW-firmware except version.h, plus src/libraries). A commit outside it never gets a bump, as the hook decides.
- `-X ours` applies to every conflicting hunk of the replay, not only banner hunks. The guard is the compare in step 5: the replay must equal the restacked commit apart from version churn, otherwise the script aborts and leaves the branch.
- The compare checks each replay against the restacked commit, not against the pre-rebase original. Damage the rebase itself did (the 14 Nov failure mode: an ours/theirs resolution that swallowed real content) is NOT detected. Not verified.
- Real edits to version.h beyond the version defines are refused, not replayed.
- The "pushed range" check counts commits of base..HEAD that are not reachable from any refs/remotes/* ref: run it after `git fetch`, a stale remote-tracking ref can make a pushed commit look unpushed.
- Not verified: macOS and Linux (only Git for Windows bash was run), a concurrent session using the same tree, core.autocrlf variants (the real-tree smokes print harmless CRLF warnings).
Commit is local only; the push waits for the coordinator's slot.
<!-- SECTION:FINAL_SUMMARY:END -->
