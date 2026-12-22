---
id: TASK-3296
title: >-
  SAT reference tests: retire or repoint the thermo-nova pin tests that skip
  while green (ADR-329)
status: To Do
assignee: []
created_date: '2026-12-06T23:40:49Z'
updated_date: '2026-12-21T23:26:23Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1270000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
ADR-329 (Accepted 2026-12-07; SAT reference = latest Alexwijn SAT 5.x release; the 7beaaf5 pin is historical) leaves tests that read the gone folder other-projects/SAT-releases-thermo-nova/ and skip while run_tests.py reports green: tests/test_thermo_nova_pin.py, the thermo-nova oracle part of tests/test_sat_classifier_parity.py, and scripts/inspect_sat_reference.py. Owner otgw-dev. Choose per file: retire (tests/test_sat_reference_snapshot_3040.py already covers the 5.x copy) or repoint at other-projects/SAT-develop/ at UPSTREAM_COMMIT; never point at a 7beaaf5 checkout as the reference.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 No test in tests/ reads other-projects/SAT-releases-thermo-nova/ (git grep shows 0 hits outside backlog and docs)
- [ ] #2 Each touched test is removed with its reason in the task notes, or runs (not skipped) against other-projects/SAT-develop/ and passes; python scripts/run_tests.py shows no new FAIL
- [ ] #3 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22: finding F20 of the agentic setup review points here. Still true on 73e5fc19f: tests/test_thermo_nova_pin.py and the thermo-nova part of tests/test_sat_classifier_parity.py compare nothing. run_tests.py counts and names skipped tests since TASK-3538, so the skip is visible, but the parity claim still has no proof. The register tests also skip without the private submodule; that is accepted and not part of this task. See docs/process/agentic-setup-reference-2026-12-21.md, chapter 13.
<!-- SECTION:NOTES:END -->
