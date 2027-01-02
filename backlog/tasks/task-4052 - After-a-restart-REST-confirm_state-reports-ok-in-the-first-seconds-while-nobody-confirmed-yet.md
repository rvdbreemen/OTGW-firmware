---
id: TASK-4052
title: >-
  After a restart REST confirm_state reports 'ok' in the first seconds while
  nobody confirmed yet
status: In Progress
assignee:
  - '@OMP-dev'
created_date: '2027-01-01 21:59'
updated_date: '2027-01-02 07:37'
labels:
  - sat
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From TASK-3986 bench (bench-3986/REPORT.md): in the first seconds after a restart REST confirm_state reports 'ok' while nobody has confirmed yet (expected: waiting/inactive until the first confirmation). Evidence bench-3986/REPORT.md. Owner @claude-dev-2 (after 4029/4030); milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 In the first seconds after a restart the REST confirm_state reports waiting/inactive until the first confirmation; a test is red on the old code.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 (OMP-dev): fix in SATcontrol.ino: _sat_confirmBooted-vlag; satConfirmView() geeft waits = state.sat.bConfirmWait || !_sat_confirmBooted door aan satConfirmDecide() (vóór initSAT() telt een start als de wacht van ADR-439; enabled=0 blijft inactive, timeout 0 blijft off), initSAT() zet de vlag. Nieuwe hosttest tests/test_sat_confirm_boot_4052.py (status vóór en na initSAT via het confirm-harness): rood op de oude code (pre 'ok 115' i.p.v. 'waiting 115'), groen op de fix (19 tests). test_sat_confirm_status_3986.py aangepast op de nieuwe regel; test_sat_confirm_wait_3986 17, test_sat_confirm_3986 14, test_sat_confirm_settings_3986 9, test_sat_confirm_receive_3986 16 groen; evaluate.py --quick 0 failed. Geen firmwarebuild.

2027-01-02 (OMP-dev): na landing van TASK-3023 (1701d4e3d) gerebased op dev; alleen versieconflicten (version.h/hash, dev-kant gehouden). Bump beta.5 -> beta.6.
<!-- SECTION:NOTES:END -->
