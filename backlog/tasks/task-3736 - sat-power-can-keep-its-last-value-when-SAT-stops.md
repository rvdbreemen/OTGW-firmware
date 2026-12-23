---
id: TASK-3736
title: sat/power can keep its last value when SAT stops
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T10:50:21Z'
updated_date: '2026-12-23T16:44:14Z'
field_updated_at:
  content: '2026-12-23T16:44:14.572Z'
labels: []
milestone: 2.0.0
dependencies: []
ordinal: 3703000
workflow_history:
  - at: '2026-12-23T16:44:14Z'
    checked: {ac: [1, 2, 3]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Power and energy are calculated only in the SAT control tick (satUpdatePowerEnergy(), SATcontrol.ino:8971), so when SAT stops, sat/power can keep its last value. Read in the code only. Same code as TASK-3730: same developer, one after the other.
Start after RC1. Robert, interactive 2026-12-23 11:42: "Vermogen blijft staan (Recommended)".
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The stale value is reproduced on the real code (host test or unit) before anything is changed
- [x] #2 A test is red before the repair and green after: when SAT stops, sat/power does not keep the last value
- [x] #3 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-23. AC1, AC2: tests/test_sat_power_stop_3736.py on the real code, 3 of 5 red with the old SATcontrol.ino and 5 of 5 green with the change. AC3: evaluate --quick 112 passed, 0 failed. Bench on beta.774 (32c9fd58b), frame replay: SAT switched off at 21.875 kW gives sat/power 0 at once and still 0 after 40 s, energy 0.755211 kWh before and after; on 772 the power stayed 12.00 and the energy jumped from 0.500 to 0.693 kWh.
<!-- SECTION:NOTES:END -->
