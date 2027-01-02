---
id: TASK-4062
title: >-
  MsgID 15 ACK behaviour and OT initialisation on Ideal Logic boilers (tester
  report)
status: To Do
assignee: []
created_date: '2027-01-02 01:37'
updated_date: '2027-01-02T01:39:00Z'
labels:
  - field-data
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-02 01:37 (tester cmdr_langers / jqqd): a workaround for MsgID 15 on Ideal Logic boilers bricked his PIC: wrong ACK, OT initialisation stops at cold start; LVP bits not set. Needs maintainer decision (label needs-maintainer-ok); no work without maintainer OK. Field data. Milestone 2.1.0/2.2.0.
<!-- SECTION:DESCRIPTION:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02 01:39 tester names UI=15 (unsupported message id) as the workaround to mask MsgID 15 on Ideal Logic.
<!-- SECTION:NOTES:END -->
