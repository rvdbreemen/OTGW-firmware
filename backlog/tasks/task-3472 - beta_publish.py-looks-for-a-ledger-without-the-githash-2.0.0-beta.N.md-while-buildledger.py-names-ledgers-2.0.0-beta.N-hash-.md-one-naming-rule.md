---
id: TASK-3472
title: >-
  beta_publish.py looks for a ledger without the githash (2.0.0-beta.N.md) while
  buildledger.py names ledgers 2.0.0-beta.N+<hash>.md: one naming rule
status: Done
assignee: []
created_date: '2026-12-16T16:22:31Z'
updated_date: '2026-12-22T00:00:30Z'
labels:
  - tooling
  - release
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1382000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
scripts/beta_publish.py looks for the build ledger under a name without the githash (2.0.0-beta.N.md), while scripts/buildledger.py names ledgers 2.0.0-beta.N+<hash>.md. For beta.635 the coordinator worked around it with OTGW_BUILD_LEDGER_DIR and a bare-name copy of the ledger. Facts from the coordinator, 2026-12-16, not re-verified by the architect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 One ledger naming rule shared by buildledger.py and beta_publish.py (and the other readers of the ledger), documented in scripts/README.md
- [x] #2 Tests red on the mismatch (a ledger named with the githash is not found), green on the fix, using the real name builders
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Related: TASK-3466 (soak gate in beta_publish.py), TASK-3467 (research into the build stamp, owner poc-dev: ledger naming is one of the githash users). Workaround used for beta.635: OTGW_BUILD_LEDGER_DIR with a bare-name copy. Created by the architect on the coordinator's order, plan only. Agent: Claude (otgw-architect), 2026-12-16.

2026-12-22: finding F34. TASK-3683 (a second copy of the ledgers) depends on this task: the copied file must be the one the publish gate read. See docs/process/agentic-setup-reference-2026-12-21.md, chapter 13.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: one name, <version>-beta.N+<githash>.md; buildledger.ledger_path finds it by the bare version too, so every reader does; beta_publish.py takes the githash from the zip in the build directory. Documented in the docstring and in docs/guides/agent-build-and-bench.md (scripts/README.md has no ledger section). AC2: tests/test_ledger_backup.py class OneName, with the real name builders; test_buildledger (41) and the ledger tests of test_beta_publish OK.
<!-- SECTION:FINAL_SUMMARY:END -->
