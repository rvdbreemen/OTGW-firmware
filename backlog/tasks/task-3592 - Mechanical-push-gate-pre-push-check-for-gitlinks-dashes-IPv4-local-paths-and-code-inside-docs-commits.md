---
id: TASK-3592
title: >-
  Mechanical push gate: pre-push check for gitlinks, dashes, IPv4, local paths
  and code inside docs commits
status: Done
assignee:
  - '@claude'
created_date: '2026-12-19T15:03:15Z'
updated_date: '2026-12-22T03:56:58Z'
labels:
  - tools
milestone: 2.0.0
dependencies: []
ordinal: 3590000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert decided 'Voer alle 7 verbeteringen door' (CLI, interactive 16:0x laptop clock, relayed by the coordinator; improvement 4 of the coordinator's self-evaluation). Today the coordinator checks every push by hand for gitlinks, dashes, IPv4, local paths and code in docs commits; a pre-push hook does it mechanically. Check, for commits pushed to origin/dev: (a) no gitlink change, except the register pointer docs/sat/decisions (exactly one gitlink line); (b) in ADDED lines no en or em dash, no unit id of the form otgw plus 12 hex, no IPv4, no local path (the laptop user name, a Windows user-profile or app-data folder); binary files skipped, with an allow-list for files that test these patterns, found by running the check over the last 200 commits of origin/dev; (c) refuse src/ or tests/ changes in a commit whose subject starts with docs( or backlog:. Override only by env OTGW_PREPUSH_SKIP=<reason>, logged to stderr.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 tests/ with a throwaway git repo: a gitlink added is refused; a register-only pointer commit is allowed; a dash, an IPv4, a local path and an otgw-<12 hex> in an added line are each refused; a clean commit is allowed; src or tests in a docs( or backlog: commit is refused; OTGW_PREPUSH_SKIP=<reason> allows and logs the reason; each new check is RED against a stub and GREEN with the script
- [x] #2 The check run over the last 200 commits of origin/dev reports counts per rule and the false-positive list; every false positive is either fixed in the rule or listed in a named allow-list with its reason
- [x] #3 Wired into .githooks/pre-push as one more check next to the existing four, documented in docs/guides/agent-build-and-bench.md and .githooks/README.md; python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Read the existing pre-push checks and reuse their ref-range handling. 2. Write the tests with a throwaway repo first (RED). 3. Write scripts/check_push_gate.py and wire it in. 4. Run it over the last 200 commits of origin/dev, report counts and false positives, add the allow-list. 5. Document, run the single-file tests and evaluate.py --quick, one commit, slot from the coordinator.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-19 otgw-docs: pushed as 405155925 (85a5d1be4..405155925) and the fail-open fixes plus ok line as ae063a36a (8347cc018..ae063a36a, ls-remote equal, cherry empty); the new hook ran on that push and printed '[push-gate] ok: 1 commits checked, 0 findings'. AC1: tests/test_push_gate.py 28 cases on a throwaway repo; RED against an always-exit-0 stub (12 failed of 22) and the 6 later cases RED on the pushed script (6 failed), GREEN 28 passed; real end-to-end push to a bare remote refused with a dash and allowed with OTGW_PREPUSH_SKIP. AC2: python scripts/check_push_gate.py --last 200 (before the fail-open fix: 8 commits with a hit, dash 10, IPv4 1, path 1, code-in-docs 1 commit; after it: dash 17); false positives fixed in the rules or listed in ALLOW with a reason (rvdbreemen read as a path, .wolf/ and i18n/ dashes, loopback); real hits go to TASK-3593. AC3: wired as the fifth pre-push check, documented in .githooks/README.md and docs/guides/agent-build-and-bench.md; evaluate.py --quick 106 passed, 0 failed. Not verified: no run of the gate on a push of someone else's lane branch (the gate only checks refs/heads/dev); a first push of a branch without origin/dev fetched skips the gate with a warning.

2026-12-22 otgw-docs (coordinator order, B2): two false positives removed. In the web UI script and under tests/webui/ a string literal that is only a dash passes (the no-value sign). Under tests/ and test/ the one made-up example address and the three documentation ranges pass; the rest of that /24 stays refused because it also holds rig addresses. tests/test_push_gate.py: 39 run, 2 red on the old gate, 39 OK on the new; --range over the B2 web UI tip daa4c9f25: 18 commits, 0 findings. The CI hygiene job has its own rules and was not changed.

2026-12-22 otgw-docs: the CI hygiene script now calls test_address_ok of check_push_gate.py, so the address exception is one rule. CI stays wider than the local gate elsewhere (all of tests/ and fixtures for addresses, data/ and tests/ for dashes); not tightened. Tests written, not run yet: a build was running.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A fifth pre-push check, scripts/check_push_gate.py, refuses on a push to dev: a gitlink change other than the register pointer, an en or em dash, otgw-<12 hex> unit id, IPv4 (loopback excepted) or local path in an added line, and src/ or tests/ files in a docs( or backlog: commit; override only with OTGW_PREPUSH_SKIP=<reason>; a pass prints an ok line. Evidence per AC: AC1 28 tests RED then GREEN plus a real push to a bare remote; AC2 the 200-commit run with counts and the false-positive fixes; AC3 hook wiring, README and guide, evaluate --quick 106 passed 0 failed. Commits 405155925 and ae063a36a on origin/dev. An automated security review found two real fail-open paths after the first push (unreadable diff headers, first-match-only IPv4); both are fixed with red tests. Not verified: other branches than dev are not checked.
<!-- SECTION:FINAL_SUMMARY:END -->
