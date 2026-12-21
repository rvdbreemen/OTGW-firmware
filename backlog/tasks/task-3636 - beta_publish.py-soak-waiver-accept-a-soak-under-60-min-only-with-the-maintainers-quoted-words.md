---
id: TASK-3636
title: >-
  beta_publish.py --soak-waiver: accept a soak under 60 min only with the
  maintainer's quoted words
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T11:09:45Z'
updated_date: '2026-12-21T11:33:52Z'
labels:
  - tooling
  - release
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3628000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Beta.694 (2026-12-21): Robert allowed a one-time 15 minute soak (interactive 11:44, verbatim: "publeiek beta's mogen, soak mag ingekort worden tot 15 minuten om een beta te publiceren voor deze keer."). scripts/beta_publish.py hard-codes MIN_SOAK_MINUTES = 60 (:75, :196) with no override, so a waived soak cannot use the script and its Pages step (ADR-321). Coordinator decision 2026-12-21: option A, a --soak-waiver flag; soak_class small and every other check stay as they are.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A verdict under 60 min is refused without --soak-waiver, as today
- [x] #2 With --soak-waiver and a non-empty quote, a PASS verdict under 60 min is accepted, and the quote is written to the build ledger and into the publish record
- [x] #3 An empty or whitespace-only --soak-waiver is refused; soak_class small stays refused also with the flag; a non-PASS verdict stays refused
- [x] #4 Test red on the old script, green on the change, and a mutant (flag ignored or quote not recorded) goes red
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Implemented 2026-12-21 by otgw-docs on the coordinator decision (option A, tooling slot granted). scripts/beta_publish.py: --soak-waiver WORDS; read_verdict(path, sha, waiver) refuses an empty or blank quote, keeps soak_class small and non-PASS refused, accepts a PASS under MIN_SOAK_MINUTES only with the quote; step 2 prints the waiver fact, a real run writes one publish ledger line soak WAIVER with the words, the PUBLISHED line and the final report carry them. Skill line added under Phase 4 step 3 of beta-release-2x.

Evidence. RED on the old script: python -m pytest -q tests/test_beta_publish.py -k SoakWaiver gave 5 failed, 1 passed (argparse refuses the unknown flag; the passing test is the unchanged refusal without a waiver). GREEN: 6 passed. Whole file: 70 passed and 1 failed before a test filter fix (the PUBLISHED row also holds the words; filter narrowed to the Log row), then the SoakWaiver class 6 passed. Mutants, each against the SoakWaiver class: M1 waiver ignored 2 failed; M2 ledger waiver line dropped 1 failed; M3 words left out of PUBLISHED 1 failed; M4 empty quote accepted 1 failed; M5 waiver also lifts class small 1 failed. All five red, script restored byte for byte (cmp).

Not done: the 200-commit false-positive run does not apply (this is a publish-time flag, not a commit gate). The whole test file was not rerun after the final test filter fix (8 min under load); only the SoakWaiver class was. AC1: tests test_15_min_without_the_waiver_is_still_refused and the existing test_soak_too_short. AC2: test_15_min_with_the_waiver_passes_and_says_so, test_a_real_run_records_the_words_in_the_ledger_and_the_published_line. AC3: test_empty_or_blank_waiver_is_refused, test_the_waiver_does_not_lift_the_class_small, test_the_waiver_does_not_lift_a_failed_soak. AC4: red/green/mutant runs above.

Full file rerun after the final test fix: python -m pytest -q tests/test_beta_publish.py gave 71 passed in 461.91s (2026-12-21).
<!-- SECTION:NOTES:END -->
