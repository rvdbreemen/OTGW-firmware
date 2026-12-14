---
id: TASK-3309
title: >-
  buildledger.py: reserve label per lane, refuse a second ledger for a label
  with another hash unless --supersedes; range-diff path as evidence field when
  rebased between bench and push
status: Done
assignee:
  - '@claude'
created_date: '2026-12-07T06:18:57Z'
updated_date: '2026-12-14T22:23:26Z'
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
- [x] #1 buildledger.py has reserve <label> <lane>; add or open refuses a second ledger for a reserved label with another hash unless --supersedes <hash> is passed, which writes a superseded-by line in the old ledger
- [x] #2 A build row gets a mandatory range-diff evidence path when the lane was rebased between bench and push, and check --for publish names a missing one
- [x] #3 Host tests: red on the old script and green on the new for the beta.566 case (three hashes, one label) and the beta.563 case
- [x] #4 python scripts/run_tests.py on the new tests is green and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Design:
- One label, one lane, one hash. The prerelease label is the build name before '+'. `reserve <label> <lane> [--hash]` records the lane in _labels.json beside the ledgers (never in the repo); when the label has exactly one ledger it binds that hash, otherwise the first open/add binds it.
- `open`/`add` for the same label with another hash are refused (exit 4) with the reserved build and the exact `--supersedes <hash>` to pass. A correct --supersedes writes `superseded-by <new build> (lane <lane>)` as a note row in the old ledger and moves the reservation; a reserved label cannot be re-reserved by another lane.
- `add ... build ... --range-diff <path>` writes `range-diff <path>` into the evidence column. `check --for publish --githash` requires that path when a bench or soak line names another commit that same_binary() accepts (the lane was rebased between bench and push). The range-diff is then the evidence that the content did not change under the bench. The four existing same-binary fixtures now carry the path, because that contract changed for them (documented here).
Evidence:
- AC1/AC2: tests/test_buildledger.py classes LabelReservations (beta.566 with e382ad5/2099a05/723d354, beta.563 with 81e62f1/e5ad048, lane conflict, supersedes must name the reserved hash, no reservation = no refusal) and RangeDiff (missing path is named, throwing the path on the build line makes check ready).
- AC3 red on the old script: `git show HEAD:scripts/buildledger.py` into OTGW_BUILDLEDGER_MODULE gives 1 failure + 16 errors (reserve/--range-diff unknown, RangeDiff red); the new script is 33 tests OK.
- AC4: `python scripts/run_tests.py test_buildledger` = 1 file, 33 tests, 0 failed; `python evaluate.py --quick` 114 checks, 0 FAIL.
Not verified: no real ledger in OTGW-field-data was reserved or superseded by a live build yet (the mechanism is exercised only in the temp dir).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
scripts/buildledger.py now keeps one ledger per prerelease label per lane. reserve <label> <lane> ties the label to a lane in _labels.json next to the ledgers; the first open/add binds the hash, and another hash under the same label is refused unless --supersedes <reserved hash> is passed, which writes a superseded-by note row into the old ledger and moves the label. add ... build ... --range-diff <path> records the range-diff in the evidence column, and check --for publish demands it when a bench or soak line names another commit of the same binary (a rebased lane). Tests: the beta.566 (three hashes) and beta.563 (two hashes) cases plus the range-diff case; 33 tests green, 1 failure + 16 errors on the old script; run_tests.py green; evaluate.py --quick 114 checks, 0 FAIL. Not verified: the mechanism has not yet been used on a live build ledger.
<!-- SECTION:FINAL_SUMMARY:END -->
