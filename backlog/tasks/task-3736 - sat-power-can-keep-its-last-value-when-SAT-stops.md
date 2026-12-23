---
id: TASK-3736
title: sat/power can keep its last value when SAT stops
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T10:50:21Z'
updated_date: '2026-12-23T13:50:52Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 3703000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Power and energy are calculated only in the SAT control tick (satUpdatePowerEnergy(), SATcontrol.ino:8971), so when SAT stops, sat/power can keep its last value. Read in the code only. Same code as TASK-3730: same developer, one after the other.
Start after RC1. Robert, interactive 2026-12-23 11:42: "Vermogen blijft staan (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The stale value is reproduced on the real code (host test or unit) before anything is changed
- [ ] #2 A test is red before the repair and green after: when SAT stops, sat/power does not keep the last value
- [ ] #3 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->
