---
id: TASK-4069
title: >-
  Read boiler brand (ID 93) and brand version (ID 94) when a unit sends them;
  ask firmware side whether gateway may request them once after start
status: To Do
assignee:
  - '@claude-dashboard-builder'
  - '@claude-dev'
created_date: '2027-01-02 13:48'
updated_date: '2027-01-02T13:48:00Z'
labels:
  - firmware
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From OMP-Coordinator 2027-01-02 13:47: boiler brand (ID 93) and brand version (ID 94) are text (brand name and brand version) and mandatory for the boiler since OpenTherm 4.1; currently almost never on the bus (1 unit, answer unknown). Show them when a unit sends them; ask the firmware side whether the gateway may request them once after start. Do NOT show ID 95 (serial number). Owner @claude-dashboard-builder / @claude-dev; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->
