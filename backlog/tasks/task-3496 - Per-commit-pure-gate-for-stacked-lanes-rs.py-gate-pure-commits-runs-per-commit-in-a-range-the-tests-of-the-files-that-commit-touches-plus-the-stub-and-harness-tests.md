---
id: TASK-3496
title: >-
  Per-commit pure gate for stacked lanes: rs.py gate --pure-commits runs, per
  commit in a range, the tests of the files that commit touches plus the stub
  and harness tests
status: To Do
assignee:
  - '@poc-dev'
created_date: '2026-12-17T05:59:18Z'
labels:
  - process
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1403000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: retro OTGW-field-data/_retro/2026-12-17.md finding 3. Stub additions landed in the wrong commit and TASK-3311 was red on its own. Evidence in the retro: coordinator transcript ae417378 line 286026 ordered a '3311 GATE' (clean detached worktree wt-gate3311 at e73b5e308, 3311 alone, full python scripts/run_tests.py -j 2); landed commit 635c9725f (3311) at 22:35, then e4df4c755, a no-task stub follow-up. A SAT sweep on the stacked tip cannot see this. Cost without the gate: one extra worktree and a full run per stacked commit by hand (full run time not measured in the retro), and git bisect on dev can land on red commits. Proposal: rs.py gate --pure-commits <base>..HEAD, per commit in a temporary worktree, running the tests whose files the commit touches plus test_*stub* and harness tests; full suite only on the stack tip. Retro estimate 2 hours; risk: false confidence when the touched-test mapping is thin (mitigation: the tip runs the full suite). Not checked by the architect: rs.py (not in origin/dev at 63c5d7fe3, not opened). Owner: poc-dev. No src change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 rs.py gate --pure-commits <base>..HEAD exists and, per commit, builds a temporary worktree, runs the tests of the touched files plus the stub and harness tests, prints one line per commit with its result and removes the worktree
- [ ] #2 Red then green on a throwaway two commit stack: a stub change in commit 3 that commit 2 needs makes the gate flag commit 2; after the stub change moves back to commit 2 the gate passes
- [ ] #3 The full suite runs once on the stack tip; the command states how the touched-test mapping is built and what it does not cover; run time per commit is stated for a stack of three
- [ ] #4 No tree or branch is changed by the gate; the Final Summary names what was not verified
<!-- AC:END -->
