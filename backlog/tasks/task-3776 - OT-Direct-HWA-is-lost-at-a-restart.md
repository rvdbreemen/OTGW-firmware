---
id: TASK-3776
title: 'OT-Direct: HW=A is lost at a restart'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-23T18:18:59Z'
updated_date: '2026-12-26T07:35:48Z'
field_updated_at:
  status: '2026-12-26T07:35:48.695Z'
  assignee: '2026-12-24T01:28:41.002Z'
  content: '2026-12-26T07:35:48.696Z'
labels:
  - firmware
  - ot-direct
milestone: 2.0.0
dependencies: []
priority: medium
type: bug
ordinal: 3735000
workflow_history:
  - at: '2026-12-23T18:21:30Z'
    status: To Do
  - at: '2026-12-24T01:28:41Z'
    from: To Do
    status: In Progress
  - at: '2026-12-26T00:39:35Z'
    checked: {ac: [1, 2]}
  - at: '2026-12-26T07:35:48Z'
    from: In Progress
    status: Done
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, interactive, 2026-12-23 19:12: "Ja, vier in 2.0.0 (Recommended)". Found by reading origin/dev deb2301e3, not reproduced yet. See OTDirect.ino:4573. HW=0 and HW=1 survive a restart (TASK-1836), HW=A does not. First confirm what the PIC does with HW=A at a restart.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The PIC behaviour of HW=A at a restart is cited from the PIC source, and the OTGW32 does the same or the difference is explained
- [x] #2 A host test is red on the old code and green on the fix
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-25 11:30, otgw-dev-2: Rebased on dev b9da4d2f2 (beta.883), local on lane/otd-land-3773-3776, not on dev, not built and not run on a gateway: TASK-3773 023018c82 (beta.896), TASK-3774 34e799b94 (beta.897), TASK-3775 ab0f59674 (beta.898), TASK-3776 05d0aac49 (beta.899). Approved by otgw-architect by reading, 2026-12-25 10:05. Host tests on 05d0aac49: 210 files, 209 green, 1 red: tests/test_sat_min_start_setpoint_3269.py, 2 of its 41 tests. The same two are red on dev; that test is behind the firmware (notes of TASK-3269, 11:29). Evidence: OTGW-field-data/_evidence/task-3775-3776/wide/result_05d0aac49.txt.

2026-12-26 otgw-docs, evidence opened and read. On dev in c351f3bbc. #1, PIC source gateway.asm 6.8: HW=A clears both hot-water bits (lines 4400 and 4401) and stores that (4408), a restart reads the same setting back (1211 to 1213), and without a thermostat the PIC starts each message of its own from a status of zero (1802). So without a thermostat hot water is off before and after a reset. The OTGW32 turned it on at HW=A and off after a restart; now it does the same as the PIC. Robert, 2026-12-23 21:56, interactive: "Uit, zoals de PIC (Recommended)". #2: test_3776_hw_a_without_a_thermostat_is_off_now_and_after_a_restart in tests/test_otd_stored_commands_3775.py, old code red, new code green. Run again on dev ecde73f20: green (OTGW-field-data/_evidence/docs-landing-ecde73f20/). Evidence: OTGW-field-data/_evidence/task-3775-3776/result.txt.

Bench on an OTGW32, beta.923, in loopback: after HW=A without a thermostat the hot-water bit is off. Evidence: OTGW-field-data/_builds/2.0.0-beta.923+6454054.md, line of 00:46.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
HW=A on an OTGW32 without a thermostat switches hot water off at once, like the PIC. On dev in c351f3bbc (beta.899).

#1: the PIC source (gateway.asm 6.8, lines 4400 to 4408, 1211 to 1213 and 1802) clears hot water at HW=A and keeps it off after a restart. The OTGW32 now does the same.
#2: test_3776_hw_a_without_a_thermostat_is_off_now_and_after_a_restart in tests/test_otd_stored_commands_3775.py, red on the old code, green on the fix (OTGW-field-data/_evidence/task-3775-3776/result.txt).

Bench, OTGW32, beta.923, simulated answers: the hot-water bit is off after HW=A (build ledger of beta.923, 00:46).
Docs: CHANGELOG, BREAKING_CHANGES and the manual.
Definition of done, checked 2026-12-26: evaluate.py --quick 0 failed; test_evaluate.py 86, test_build.py 16 and test_rtc_layout_check.py 17 tests OK, 1 skipped (OTGW-field-data/_evidence/docs-landing-2a1e22fd4/). Built in 2.0.0-beta.934+888ed60; the host test round of that build is green.

Not tested: a real boiler with hot water.
<!-- SECTION:FINAL_SUMMARY:END -->
