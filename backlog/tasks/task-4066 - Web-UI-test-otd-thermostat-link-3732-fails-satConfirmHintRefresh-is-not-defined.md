---
id: TASK-4066
title: >-
  Web UI test otd-thermostat-link-3732 fails: satConfirmHintRefresh is not
  defined
status: To Do
assignee: []
created_date: '2027-01-02 08:46'
labels:
  - webui
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-02 08:45: dev is red -- tests/webui/otd-thermostat-link-3732.test.mjs (11 tests) fails with 'satConfirmHintRefresh is not defined' since d34bfb45f (ADR-439 step 8): the test cuts functions out of v2.js and misses the new one. Repair the test (red/green). Owner @claude-webui; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->
