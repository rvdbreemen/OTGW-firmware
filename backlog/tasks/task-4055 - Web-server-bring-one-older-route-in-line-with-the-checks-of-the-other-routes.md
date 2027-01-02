---
id: TASK-4055
title: 'Web server: bring one older route in line with the checks of the other routes'
status: In Progress
assignee:
  - '@claude-dev-22'
created_date: '2027-01-02T00:08:00Z'
updated_date: '2027-01-02T08:27:11Z'
field_updated_at:
  status: '2027-01-02T07:51:58.828Z'
  content: '2027-01-02T08:27:11.767Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: high
workflow_history:
  - at: '2027-01-02T07:51:58Z'
    from: To Do
    status: In Progress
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
2027-01-02: fix this first (Robert); own task for the water total (TASK-4056); beta.2 publication goes on; backports still open (option A).

2027-01-02 fix ready for this line as 2.0.5-beta.2, same change as on dev (030887732). Host test red on the old code and green with the fix. Not built yet and not run on a unit. The stable release waits for the maintainer. Evidence is with the coordinator.

2027-01-02 CHANGELOG line added for this line, text agreed with OMP-Coordinator as neutral.
<!-- SECTION:NOTES:END -->
