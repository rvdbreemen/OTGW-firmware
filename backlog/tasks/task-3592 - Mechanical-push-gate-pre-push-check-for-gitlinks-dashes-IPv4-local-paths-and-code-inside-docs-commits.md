---
id: TASK-3592
title: >-
  Mechanical push gate: pre-push check for gitlinks, dashes, IPv4, local paths
  and code inside docs commits
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-19T15:03:15Z'
updated_date: '2026-12-19T15:18:32Z'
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
- [ ] #1 tests/ with a throwaway git repo: a gitlink added is refused; a register-only pointer commit is allowed; a dash, an IPv4, a local path and an otgw-<12 hex> in an added line are each refused; a clean commit is allowed; src or tests in a docs( or backlog: commit is refused; OTGW_PREPUSH_SKIP=<reason> allows and logs the reason; each new check is RED against a stub and GREEN with the script
- [ ] #2 The check run over the last 200 commits of origin/dev reports counts per rule and the false-positive list; every false positive is either fixed in the rule or listed in a named allow-list with its reason
- [ ] #3 Wired into .githooks/pre-push as one more check next to the existing four, documented in docs/guides/agent-build-and-bench.md and .githooks/README.md; python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
1. Read the existing pre-push checks and reuse their ref-range handling. 2. Write the tests with a throwaway repo first (RED). 3. Write scripts/check_push_gate.py and wire it in. 4. Run it over the last 200 commits of origin/dev, report counts and false positives, add the allow-list. 5. Document, run the single-file tests and evaluate.py --quick, one commit, slot from the coordinator.
<!-- SECTION:PLAN:END -->
