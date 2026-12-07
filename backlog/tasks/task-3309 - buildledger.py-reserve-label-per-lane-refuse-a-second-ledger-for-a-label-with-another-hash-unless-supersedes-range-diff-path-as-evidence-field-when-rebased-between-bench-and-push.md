---
id: TASK-3309
title: >-
  buildledger.py: reserve label per lane, refuse a second ledger for a label
  with another hash unless --supersedes; range-diff path as evidence field when
  rebased between bench and push
status: To Do
assignee: []
created_date: '2026-12-07T06:18:57Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1280000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From the daily retro 2026-12-07 finding 6 (OTGW-field-data/_retro/2026-12-07.md). One label, several binaries: beta.566 has three githashes (723d354 failed, e382ad5, 2099a05) and beta.563 has two (81e62f1, e5ad048). 'Pushed differs from benched' needs a hand-written note each time. The ledger rule says a different binary than the soaked one needs its own soak line or a waiver in the maintainer's words. Recurrence of the 2026-12-05 retro item 6. Scope: scripts/buildledger.py and its tests.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 buildledger.py has reserve <label> <lane>; add or open refuses a second ledger for a reserved label with another hash unless --supersedes <hash> is passed, which writes a superseded-by line in the old ledger
- [ ] #2 A build row gets a mandatory range-diff evidence path when the lane was rebased between bench and push, and check --for publish names a missing one
- [ ] #3 Host tests: red on the old script and green on the new for the beta.566 case (three hashes, one label) and the beta.563 case
- [ ] #4 python scripts/run_tests.py on the new tests is green and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->
