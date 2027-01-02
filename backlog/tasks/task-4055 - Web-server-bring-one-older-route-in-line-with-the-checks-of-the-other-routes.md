---
id: TASK-4055
title: 'Web server: bring one older route in line with the checks of the other routes'
status: To Do
assignee:
  - '@claude-dev-22'
created_date: '2027-01-02 00:08'
updated_date: '2027-01-02T00:26:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Details are with the coordinator. Check the 1.x line too. Owner @claude-dev-22; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Fix lands on dev for 2.1.0-beta.3, on release/2.x for 2.0.4 and on otgw-1.x.x for 1.x, shortly after each other, with no public report.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Details are private with the coordinator (already in the pineut notes); do not put a route, parameter, path or example in the backlog, a commit, the CHANGELOG or Discord before a fix exists. Existing behaviour, not something from TASK-4019; read in code only, 1.x not checked.

2027-01-02 00:23 Robert DM 1588714037284438188: /pic: fix first, do not report it publicly ('we fixen het gewoon'); /dhw_water.json own task (TASK-4056) ok. 07:00 publication of 2.1.0-beta.2 goes on. Backports 2.0.4/1.x still open (option A).

2027-01-02 00:26 Robert DM 1588714346299662542: follow the advice = 3 fixes for 2.1.0-beta.3, 2.0.4 and 1.x, release shortly after each other; lane local until just before the beta.3 build; no public report.
<!-- SECTION:NOTES:END -->
