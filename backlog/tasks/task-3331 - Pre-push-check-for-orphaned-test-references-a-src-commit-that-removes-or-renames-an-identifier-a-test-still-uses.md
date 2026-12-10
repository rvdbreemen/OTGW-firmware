---
id: TASK-3331
title: >-
  Pre-push check for orphaned test references: a src commit that removes or
  renames an identifier a test still uses
status: Done
assignee:
  - '@claude'
created_date: '2026-12-09T06:03:13Z'
updated_date: '2026-12-10T19:38:04Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1296000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: OTGW-field-data/_retro/2026-12-09.md finding 1 (host tests left red by src commits, found days later by sweeps; 6 repair commits in 48 h: 4e27421ab, 7787f27f0, 08afbd1a3, 24f76fcc9, 8286de3dd, 285eacd62). Example: commit 90b748952 (TASK-3284, 5 Dec) removed SAT_L3 and left tests/test_sat_consumption.py, tests/webui/sat-hot-water-one-card.test.mjs and tests/webui/sat-target-not-in-settings.test.mjs red for about 2 days; .githooks/pre-push runs only the task-id and bump checks. Proposal: scripts/check_orphaned_test_refs.py, called from .githooks/pre-push on the pushed commits that touch src/: take the identifiers (6 or more characters, for example SAT_L3, sendApiBusyLowHeap) that a commit removes or renames, search tests/ and test/host/ at the pushed tip, print the files that still use them. WARN for the first week, then refuse unless the same range also touches that test file. A token length floor and an allow-list file limit false positives. Scope: coordinator-own tool and hook. No implementation in this task creation.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red on 90b748952: the check names tests/test_sat_consumption.py, tests/webui/sat-hot-water-one-card.test.mjs and tests/webui/sat-target-not-in-settings.test.mjs
- [x] #2 Green on 285eacd62 (the repair commit): the check passes
- [x] #3 A host test runs the real script on a temporary git repository: red when a commit removes an identifier a test still uses, green when the same range also fixes the test; run output quoted
- [x] #4 pre-push calls the script; first week it only warns (the switch to refuse is a dated line in the script and the task notes); an allow-list file exists and is documented
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Reuse check: no open-source tool fits (the check needs the removed tokens of a git diff against the test tree at the pushed tip, wired into our pre-push); it follows scripts/check_prerelease_bump.py (same --pre-push/--range/--root/--ref shape, same branch rules). About 190 lines of Python, stdlib only.

Design (agreed with the coordinator 2026-12-09 07:09 and 07:14): per non-merge commit touching src/, tokens of 6+ characters from removed diff lines that no added line of the same commit has, only identifier-like ones (underscore, digit or inner capital), only when gone from src/ at the tip; then git grep -lw in tests/ and test/host/ at the tip; test files that any commit of the push touches are not reported. KNOWN BLIND SPOT, stated in the script header: names that are one lowercase word (for example process) are not seen. The filter exists because the unfiltered check gave 3 false alarms (widest, divided, commit 6620332fc) in the last 50 src commits.

Evidence AC1/AC2, real script, --range c^..c: 90b748952 names tests/test_sat_consumption.py (SAT_L3), tests/webui/sat-hot-water-one-card.test.mjs (SAT_L2, SAT_L3) and tests/webui/sat-target-not-in-settings.test.mjs (SAT_L2, SAT_L3), nothing else; 285eacd62 prints nothing, exit 0. Survey of the last 50 non-merge src commits on origin/dev, each as its own range (stricter than a push): before the identifier filter 2 commits gave output (90b748952 true, 6620332fc 3 false); the filter removes the 3 and keeps the 3 true files. Tests that run the real history fail with a fetch --unshallow hint when a commit is missing, they never skip.

Evidence AC3, tests/test_check_orphaned_test_refs.py (20 tests, 41 passed together with test_prepush_bump_check.py and test_backlog_prepush_task_id.py, 266 s): temporary git repos for red (removed identifier still used by a test), green (same range fixes the test, or touches it), rename, moved inside src/, still used elsewhere in src/, short token, allow-list, filter (SAT_L3/sendApiBusyLowHeap/satSetL2 reported, widest/divided/process not), mode and date, pre-push stdin, skipped refs. Mutants of the real script go red: dropping the touched-file rule fails test_green_test_touched_in_the_same_commit; dropping the identifier filter fails test_plain_lowercase_words_are_not_reported and test_blind_spot_single_lowercase_word_name_is_not_seen; dropping the gone-from-src rule fails test_still_used_elsewhere_in_src_is_not_flagged. python evaluate.py --quick: 104 passed, 0 warnings, 0 failed.

Evidence AC4: .githooks/pre-push runs the script with the ref lines; TestHookWiring runs the real hook in a temporary repository: with the new hook it prints [orphan-ref] ... tests/test_core.py uses legacyCounterName and exits 0, with the hook from HEAD (no call) both hook tests fail. Mode: warn-only, REFUSE_FROM = 2026-12-16 is the EARLIEST date, not an automatism: the switch to refuse happens only after the false-alarm overview of the first week and the coordinator's confirmation. scripts/orphaned_test_refs.allow exists (empty, documented), .githooks/README.md has the third check. Bypass: OTGW_ORPHANREF_HOOK_DISABLE=1. The hook line is a push-gate change: pushed only in the coordinator's slot.

2026-12-10 backlog audit (maintainer rule via coordinator): all 4 ACs were ticked; code on origin/dev (8f3393dc0 scripts/check_orphaned_test_refs.py), first in beta.581.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
All four ACs ticked with evidence in the notes: red on 90b748952 naming the three orphaned tests, green on 285eacd62, a host test running the real script on a temporary git repository, and pre-push calls the script (warn first, dated switch to refuse, allow-list documented). Code on dev, first in v2.0.0-beta.581. Nothing open, nothing forced.
<!-- SECTION:FINAL_SUMMARY:END -->
