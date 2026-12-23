---
id: TASK-3460
title: >-
  CI push-hygiene job and gitlink pre-commit hook: mechanical checks replace the
  manual diff check before a push to dev and lane branches
status: Done
assignee:
  - '@claude'
created_date: '2026-12-16T12:19:09Z'
updated_date: '2026-12-23T09:24:48Z'
labels:
  - ci
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1371000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Today the coordinator checks every push by hand for dashes, gitlinks, unit ids and IP addresses (pipeline analysis 2026-12-16, step 7). A stray docs/sat/decisions gitlink got into a commit twice on 2026-12-16 (commit e7a5b55d0, a helper script) and was caught by a person, not by a hook (analysis, 'What does not' item 2). Robert approved this on 2026-12-16 as proposals B and E, interactive, relayed by the coordinator. Source: OTGW-field-data/_comms/pipeline_analysis_2026-12-16.md. This task creates no code; it is the plan with evidence rules for the developer who implements it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A CI job runs on pushes to dev and lane/** and checks the ADDED lines of the push for: en and em dashes, gitlink changes (only the register pointer docs/sat/decisions is allowed), the unit-id pattern otgw-<12 hex>, IPv4 addresses outside test fixtures, and a _VERSION_PRERELEASE bump for every commit that touches src/OTGW-firmware or src/libraries. Evidence: workflow file path and one run URL per check.
- [x] #2 A pre-commit hook rejects any gitlink change unless a documented environment variable is set by the coordinator; the variable name and the doc that names it are in the evidence. The register-pointer commit by the coordinator still passes with the variable set.
- [x] #3 Red then green per check: the red case for the gitlink check is a commit of the shape of e7a5b55d0 (a stray docs/sat/decisions gitlink in a script commit), rejected by the hook and flagged by the CI job; one red case each for a dash, a unit id, an IPv4 outside fixtures and a missing bump; then green on a clean commit. Evidence: commands, exit codes and run URLs, not a statement.
- [x] #4 The job is run over the last commits of dev as a dry run and the hits are listed (count, and which are false positives), so the false-positive rate is known before the manual check is dropped. Not known today: the rate.
- [x] #5 The push checklist names the job. The manual check by the coordinator stays until Robert says it can go; this task does not remove it.
- [x] #6 The Final Summary states what was NOT verified (for example pushes from forks, rebases that rewrite many commits, binary files) and names the follow-up task id or none.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16 otgw-dev: built in lane lane/ci-hygiene-3460 (local, commit d4d1e9c43 on origin/dev ae2d358d8, not pushed). Files: scripts/check_push_hygiene.py (checks, range and staged modes), .github/workflows/push-hygiene.yml (push to dev and lane/**), section 0 of .githooks/pre-commit (refuses any staged gitlink unless OTGW_GITLINK_ALLOW=1, named in .githooks/README.md), tests/test_push_hygiene.py, push checklist line in docs/guides/pr-checklist.md. Reuse: the bump check calls the existing scripts/check_prerelease_bump.py; the other checks are a few regexes over git show output, so no library search was needed (trivial glue, project rules).

Red then green, local: tests/test_push_hygiene.py 14 tests OK. Each check mutated in a copy of the script goes red in exactly its own test (dash 1, unit-id 1, ipv4 1, gitlink 2, bump 1, staged guard 1 red test each) and the pre-commit of origin/dev (without section 0) goes red on test_red_staged_gitlink_is_refused. The e7a5b55d0 shape is test_red_gitlink_in_a_script_commit_like_e7a5b55d0; on the real commit e7a5b55d0 itself (it exists on lane/poc-ring) the script reports: gitlink docs/sat/decisions, pointer changed outside a register pointer commit. The register pointer commit shape passes in range mode (subject says register pointer) and in the hook with OTGW_GITLINK_ALLOW=1.

Dry run (AC4) over the last 300 commits of origin/dev ae2d358d8, first version of the rules: 44 findings (dash 36, ipv4 8), no gitlink, no unit-id, no bump finding. After reading them I added three documented exemptions: the web UI data files and tests/ for the dash (the em dash is the UI glyph for unknown), adr-kit open-question lines (their answer separator is an em dash), and the neutral addresses 192.168.4.1 (ESP SoftAP) and the public resolvers 1.1.1.1, 8.8.8.8, 8.8.4.4, 9.9.9.9. Rerun: 21 findings (dash 16, ipv4 5), all in text a person wrote: 14 dashes and 1 address in backlog task notes, 2 dashes in ADR status lines (ADR-102, ADR-139), 4 bench unit addresses in ADR-267 and agent-build-and-bench.md. By my reading these are true hits of the rule as the coordinator applies it by hand; the first run had about 23 of 44 that I judged false positives (adr-kit separator 12, UI glyph 8, three neutral addresses), so the false positive rate before the exemptions was about half and after them I found none; that judgement is mine, not Robert, and the coordinator should confirm the exemptions before the manual check is dropped.

2026-12-19, PR 733: merging origin/dev into this lane was refused by the new gitlink guard itself, because dev had moved docs/sat/decisions in a register pointer commit: every merge of dev into a lane after such a commit would be refused. Fix in scripts/check_push_hygiene.py run_staged(): during a merge a staged pointer equal to MERGE_HEAD:<path> passes (taken over, not written); a pointer of its own is still refused. The staged diff now uses --no-abbrev (the abbreviated sha never matched). Red then green: tests/test_push_hygiene.py HookGuard.test_green_merge_takes_the_pointer_of_the_merged_branch failed on the old script (commit refused: it changes a submodule pointer) and passes on the fix; test_red_merge_with_a_pointer_of_its_own passes on both. Full file: 16 passed.

PR 733 merged into dev as 5bda4fddd7 on Robert's ask "PR 733 mergen" (interactive, 21:01 UTC 2026-12-19); CI on head 8b64eb18d1 all green (esp32-combo build, CodeQL, evaluate --quick, push hygiene, claude-review). The open ACs stay open; the task stays In Progress.

2026-12-22 otgw-docs: CI red proof on throwaway branch lane/hygiene-red-3460 (deleted afterwards, coordinator GO): unit id runs/50946647052 (one finding, unit-id), IPv4 runs/50947420479 (one finding, ipv4, an invented private address; the address range reserved for documentation is exempt and stayed green). Earlier runs: dash 49805526484, gitlink 49805800721, green 49805140497. The missing-bump CI case was not pushed: the local hooks refuse such a commit and the bypass is maintainer only; the coordinator asks Robert for one use.

2026-12-22 otgw-docs: missing-bump red run on GitHub. Robert, interactive 09:35, question 9 (one use of OTGW_BUMP_HOOK_DISABLE for one test commit on a throwaway branch, branch deleted afterwards): "A. Ja, één keer (Recommended)". One commit f597c1d4b (one comment line in src/OTGW-firmware/debugFlags.h, no bump) on lane/ci-proof-3460, pushed once. Run https://github.com/rvdbreemen/OTGW-firmware/actions/runs/51014947254: failure, one finding "bump f597c1d4b src/OTGW-firmware/debugFlags.h no _VERSION_PRERELEASE bump of its own". Same result from check_push_hygiene.py --range origin/dev..HEAD before the push. Branch deleted on the remote (ls-remote empty) and locally; nothing went to dev.

2026-12-22 otgw-docs, exact use of the bypass: Robert allowed one commit and one push with OTGW_BUMP_HOOK_DISABLE, and that is what happened. The variable was set for the commit (the first try was refused by another check, the adr-judge regex budget, so nothing was committed; the second try made f597c1d4b) and for its one push. It was not set for the branch delete.

2026-12-23: the CI job was red on three pushes of this morning (ccc3450ca, 845ef3a35, e26cb42a8) while the local pre-push gate accepted them. Cause: check_push_hygiene.py had its own exceptions and did not read the ALLOW table of check_push_gate.py, which allows dashes in .wolf/ because the OpenWolf hooks write them. Repair (Robert, interactive 10:16: "De CI op GitHub geeft fouten. Check en fix dat."): CI uses the ALLOW table too for the dash, unit id and address checks. Evidence: tests/test_push_hygiene.py 2 of 26 red on the old script, 26 of 26 green on the repair; tests/test_push_gate.py 41 of 41; the three commits give 0 findings, a dash in a .ino file (d33a9123b) and in docs/ (879d5291e) stays red.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Code is on dev (PR 733, later TASK-3643) and the job (.github/workflows/push-hygiene.yml) runs on every push to dev and lane/**. AC1 and AC3, CI red runs under https://github.com/rvdbreemen/OTGW-firmware/actions/runs/: dash 49805526484, gitlink 49805800721, unit id 50946647052, IPv4 50947420479, missing bump 51014947254; green run 49805140497. The job also caught real dashes on dev (runs 50917108061, 50675614131). AC2, AC4, AC5: as recorded in the notes.
Not verified: pushes from forks, rebases or force pushes that rewrite many commits, binary files (only added text lines are scanned). The three rule exemptions (UI data and tests for dashes, adr-kit question lines, neutral and documentation addresses) are not confirmed by Robert. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
