---
id: TASK-4045
title: 'Treat a modulation outside 0-100 as unknown in gas use, self-tune and capacity'
status: To Do
assignee:
  - '@claude-dev'
created_date: '2027-01-01 20:28'
updated_date: '2027-01-01T20:29:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-01 20:23 (GitHub #758, Immergas): modulation can be outside 0-100 (e.g. -100 at TP=0 and 126 at TP=80). In 2.x code: 126 counts as full capacity (SATcontrol.ino:7081-7083); -100 can give negative gas use on MQTT (:6838-6839); the self-tune curve uses it (:3768-3772); CS only via solar gain (off by default). Task: treat modulation outside 0-100 as unknown in gas use, self-tune and capacity. Self-tune/solar gain are SAT behaviour -> put to Sergeant D first. See TASK-4044 and register entry 728.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Modulation outside 0-100 is treated as unknown in gas use, self-tune and capacity; SAT behaviour parts are put to Sergeant D first; a test is red on the old code.
<!-- AC:END -->
