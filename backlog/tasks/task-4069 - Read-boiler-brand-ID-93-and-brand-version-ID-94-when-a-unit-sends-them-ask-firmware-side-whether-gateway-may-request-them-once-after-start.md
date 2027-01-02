---
id: TASK-4069
title: >-
  Backend dashboard: show the boiler's brand name and version from message IDs
  93 and 94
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
Suggestion of Schelte Bron (#core-otgw-talk 1588915991205781596; OMP-Coordinator 2027-01-02). IDs 93 (brand) and 94 (brand version) hold text, one character per message, and are mandatory for a boiler since OpenTherm 4.1; currently almost never on the bus (in locally kept frames of 2 January 2027 only one unit had them asked, by the gateway, and its boiler answered 'unknown data ID'). Follow-up of TASK-4068. Do NOT show ID 95 (serial number). Owners @claude-dashboard-builder / @claude-dev; milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The dashboard shows brand and version as soon as a unit delivers them, and keeps the maker code otherwise.
- [ ] #2 The firmware side answers whether the gateway may ask 93 and 94 once after the start (bus load, boilers that refuse).
- [ ] #3 ID 95 (serial number) is never shown.
<!-- AC:END -->
