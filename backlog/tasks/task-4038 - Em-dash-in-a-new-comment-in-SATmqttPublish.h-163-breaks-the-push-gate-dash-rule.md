---
id: TASK-4038
title: >-
  Em-dash in a new comment in SATmqttPublish.h:163 breaks the push gate dash
  rule
status: To Do
assignee:
  - '@claude-dev-2'
created_date: '2027-01-01 16:14'
updated_date: '2027-01-01T20:32:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: low
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 16:12: the em dash in the new comment at src/OTGW-firmware/SATmqttPublish.h:163 made the push gate refuse (bypassed with reason at TASK-3792 landing). Change the em dash to a hyphen so the push gate is clean. Owner @claude-dev-2; milestone 2.0.5.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The comment in SATmqttPublish.h has no em dash and the push gate passes.
<!-- AC:END -->
