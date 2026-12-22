---
id: TASK-3661
title: >-
  beta_publish.py refuses a real publish outside 07:00 to 22:00 or within 3
  hours of the last public 2.x beta
status: Done
assignee:
  - '@claude'
created_date: '2026-12-21T23:22:12Z'
updated_date: '2026-12-21T23:22:21Z'
labels:
  - tooling
  - release
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3647000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Finding F35. The publish window (Robert, 2026-11-27) had no gate. By the publish times on GitHub three betas went out against it: beta.503 (22:48, 2 h 32 after beta.496), beta.629 (22:50) and beta.637 (00:51). Source: docs/process/agentic-setup-reference-2026-12-21.md, chapter 13. Robert approved the six improvements in the Cowork session, 2026-12-22: "Ik ben akkoord, voer ze uit".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A real run is refused before anything is created when the time is outside 07:00 to 22:00 Europe/Amsterdam or the newest published 2.x beta is less than 3 hours old; a dry run only reports it
- [x] #2 --window-exception with a reason goes around it and is written to the ledger, the PUBLISHED line and the report; an empty reason is refused
- [x] #3 Tests are red on the old script and green on the new one; the other beta_publish suites stay green
- [x] #4 The beta-release-2x skill describes the check and the exception
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1 and AC2: step 1b, after the preflight. Drafts, 1.x betas and stable releases do not count; a release list that cannot be read is a refusal. AC3: class PublishWindow, 12 tests, on the old script 9 failures and 7 errors (subtests counted), on the new one OK; the whole tests/test_beta_publish.py 83 OK, the capture and pages suites OK. AC4: Phase 4 step 3. Limits: the clock is read when the run starts, the publish follows some minutes later; the cut times of the release train are not checked; Windows without tzdata uses the zone of the machine and prints the offset. Not verified: a real run against GitHub.
<!-- SECTION:FINAL_SUMMARY:END -->
