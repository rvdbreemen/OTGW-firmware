---
id: TASK-3493
title: >-
  Pre-commit guard: refuse a staged change of the private register pointer
  docs/sat/decisions unless the subject says it is a pointer commit; rs.py
  finish stages named paths only
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T05:57:31Z'
updated_date: '2026-12-23T07:54:59Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1400000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: retro OTGW-field-data/_retro/2026-12-17.md finding 1 (evidence cited there, read by the architect on 2026-12-17). The private register is the submodule docs/sat/decisions. Today nothing mechanical stops a blanket add from staging its gitlink. Evidence in the retro: lane transcript f1fafa03 lines 1910 and 1915 show a staged pointer that would have moved the register from a368e001c back to an older commit, line 1943 and 1952 show it caught by hand, 422 hits for 'gitlink' in that one transcript; .githooks/pre-commit (163 lines) has no check for mode 160000 or docs/sat/decisions (grep finds only the post-checkout submodule init); the landed commit is clean (git ls-tree 1e26659c4 docs/sat/decisions = a6277898c, as in 635c9725f and c34a91ebf), so the defence today is lane discipline, not a gate. Risk: one miss moves the private pointer backwards on dev, silently, and reviewers rarely look at a private register. Proposal: in .githooks/pre-commit fail when git diff --cached --raw shows mode 160000 for docs/sat/decisions unless the subject starts with 'docs(sat):' or contains 'register pointer' (the 7 legitimate pointer commits of the window match one of the two); and fix rs.py finish to git add named paths only. Not checked by the architect: rs.py (not in origin/dev at 63c5d7fe3, location unknown to me, not opened; the retro names it from a transcript). Cost estimate from the retro: about 20 lines of shell, 30 min; risk: a false block on a legitimate pointer commit, bypass is the subject form. Owner: poc-dev. No src change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Guard in .githooks/pre-commit: a staged changed pointer for docs/sat/decisions with a subject like 'TASK-1234: x' is refused with a message that names the two allowed subject forms; red run shown on the old hook, same input refused on the new one
- [x] #2 Same pointer change with the subject 'docs(sat): register pointer ...' and with a subject containing 'register pointer' passes; a commit with no pointer change passes; the three runs are shown
- [x] #3 rs.py finish stages only the paths it is given (no add -A, no add .); a test or a dry run with a dirty gitlink in the tree shows the gitlink stays unstaged; red on the old script, green on the new
- [x] #4 The hook text and rs.py change are in the same commit as their test; python scripts/run_tests.py shows no new failure; what was not verified (for example a real pointer commit through the live submodule) is named in the Final Summary
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
poc-dev's local rs.py (a local tool outside the repo) is where the pointer got staged: finish() runs 'git add -u' at line 85, which stages a dirty docs/sat/decisions gitlink. Fix there: git add -- <the paths of the original commit> only (orig_files(c)), then the staged-versus-original comparison it already prints stays as the second check. AC3 is tested against that script; it lives outside the repo, so the test copies a minimal fixture and the Final Summary names that the real script was run by hand.

Guard built in .githooks/commit-msg (Pass 0, before the TASK-NNN pass), because the subject is only visible there; pre-commit does not see it. It refuses when git diff --cached --raw -- docs/sat/decisions shows mode 160000 and the lowercased subject neither starts with docs(sat): nor contains register pointer. Test tests/test_commit_msg_register_pointer.py runs the real hook in a scratch repo with a gitlink made by update-index --cacheinfo: 4 tests OK on the new hook; with COMMIT_MSG_HOOK pointing at the old hook text the refused case FAILS (old hook exits 0, 0 != 1), the other three pass as before. Related hook tests test_commit_msg_hook_text.py, test_done_gate.py, test_done_gate_waiver_form.py rc 0. AC3 (rs.py) is not in the repo: poc-dev's local tool outside the repo now stages only the paths of the original commit (git add -A -- <those paths>) instead of git add -u; compiled, not run against a real pick (not verified); no repo test is possible, so AC3 is not ticked. AC4 not ticked: the full run_tests.py sweep has not run yet; a real pointer commit through the live submodule was not tried.

AC3 work 2026-12-20 (otgw-dev). poc-dev's local rs.py is gone (scratchpad lost, handoff note), so per the coordinator's option A the tool is now in the repo: scripts/restack.py with tests/test_restack.py. Existing tools checked first (grep scripts/ bin/ tests/ for restack, rebump, git add): bin/rebump-range.sh re-applies prerelease bumps (TASK-3352) and does not re-stage commits; nothing else restages by path, so a new small script was justified. restack.py: pick <commit>... does cherry-pick --no-commit then finish; finish does git add -A -- <paths of the original commit> only (never -u, never -A without paths, never .), requires the staged set to equal those paths (exit 4 and no commit otherwise), commits with -C <orig> so message and author stay; exit 3 on a conflict, 5 when the change is already in HEAD, --dry-run stages and checks only. Test (scratch repo with a dirty gitlink, nested repo whose HEAD moved after the pointer commit): green = the new commit holds exactly a.txt and b.txt and the gitlink stays ' M sub' unstaged. RED on the old logic, two mutants of the script: M1 'git add -u' with the staged-set check kept: refused, exit 4, nothing committed (second layer works alone); M2 'git add -u' with the check removed (what rs.py did): the commit contains 'sub' (the register pointer) = the defect. Plus conflict (exit 3, names a.txt, finish after hand resolution commits only named paths), dry run, and a text guard that the script holds no blanket add. Run: python -I tests/test_restack.py, Ran 6 OK (native Windows, git 2.x). Honest limits: the real private submodule docs/sat/decisions was not used (a nested scratch repo stands in, as the hook test does); the real rs.py was never run (gone), so M2 is a reconstruction of its documented git add -u line, not the original file. AC4 follows after the push (hook text + test already landed with AC1/AC2; run_tests result and Final Summary then).

AC3 ticked 2026-12-20 after push 61cb02fb7 (origin/dev read back, cherry 0): red on both mutants of the old git add -u logic, green on scripts/restack.py, tests/test_restack.py Ran 6 OK. NOT verified: the real private submodule docs/sat/decisions (a nested scratch repo stands in) and the original rs.py (gone, only reconstructed from its documented git add -u line). AC4 left open on purpose: the hook text and its test landed together earlier (AC1/AC2) and restack.py landed with its test in 61cb02fb7, but python scripts/run_tests.py was only run for tests/test_restack.py (PASS 1/1), not the full suite; the full run needs a test slot.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
The guard sits in .githooks/commit-msg (Pass 0), not in pre-commit as AC1 words it, because only commit-msg sees the subject. It refuses a staged change of the docs/sat/decisions gitlink unless the subject starts with docs(sat): or contains 'register pointer' (AC1, AC2). The restage tool is scripts/restack.py (AC3).
AC4: hook and test in one commit (0e52a9e18), restack.py and its test in 61cb02fb7; full sweep on src of 16e6e0871, 850 files: test_commit_msg_register_pointer (4) and test_restack (6) PASS, none of the 6 red files concerns this task (one, test_open_questions_status, was not rerun); both rerun 2026-12-23, OK.
Not verified: a real pointer commit through the private submodule (a scratch repo stands in) and the lost original rs.py.
Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
