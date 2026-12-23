---
id: TASK-3784
title: >-
  SAT power range: MsgID 15 wins over the typed boiler maximum and minimum
  (reverses the beta.774 order)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-23T23:19:21Z'
updated_date: '2026-12-23T23:36:19Z'
field_updated_at:
  status: '2026-12-23T23:19:27.357Z'
  assignee: '2026-12-23T23:19:27.357Z'
  content: '2026-12-23T23:36:19.430Z'
labels:
  - sat
  - energy
  - rc2-blocker
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 3743000
workflow_history:
  - at: '2026-12-23T23:19:22Z'
    status: To Do
  - at: '2026-12-23T23:19:27Z'
    from: To Do
    status: In Progress
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert, 23:19 UTC 2026-12-23: "nee, MsgID 15 moet winnen." This replaces his answer of 23:16 UTC ('Dev houden, stap porten') for the precedence and confirms his interactive 19:02 answer 'MsgID 15 wint'; it supersedes the 11:38 choice 'typed value wins' (TASK-3730 plan). beta.774 (32c9fd58bc) has, per value, typed setting > MsgID 15 > estimate (satBoilerPowerRange(), SATcontrol.ino:5119). New order per value: MsgID 15 byte when not 0 > typed setting (satboilercapacity when not the 24 kW default; satboilerminpower when > 0) > estimate (maximum 24 kW default, minimum 20 % of the maximum). The SAT setup wizard step (TASK-3783) follows this order. Only sat/power, the energy counters and the gas estimate use the range; control is unchanged. No code on dev before RC1: lane branch and draft PR.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 satBoilerPowerRange(): per value MsgID 15 (byte not 0) first, then the typed setting, then the estimate; power_*_source reports it
- [ ] #2 Host test on the real SATcontrol.ino: the case 'MsgID 15 present and a typed value' fails on beta.774 and passes on the fix; the other power tests pass
- [ ] #3 Docs (MQTT.md, openapi.yaml, manuals, settings help) and the settings help text say that the setting applies only when the boiler does not report MsgID 15
- [ ] #4 Build verifies, evaluate.py --quick no new FAIL, prerelease bumped at landing
- [ ] #5 Bench by the bench-tester: replay MsgID 15 = 35 kW / 25 % with satboilerminpower 5 kW gives 8.75 kW at MsgID 17 = 0 % (beta.774 gives 5 kW)
- [ ] #6 Release note: the order changed against beta.774
- [ ] #7 Unknown minimum (no MsgID 15 low byte, satboilerminpower 0) gives 20 % of the active maximum (also the hot water maximum), never 0 kW; host test covers it
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Robert, 23:20 UTC 2026-12-23: "minimum = 20% van het maximum vermogen, niet 0". When MsgID 15 reports no minimum (low byte 0 or above 100) and satboilerminpower is 0 (unknown), the minimum is 20 % of the active maximum, never 0 kW; the stored 0 means unknown, not a power.

Robert, interactive 23:35 UTC 2026-12-23: "Nieuwe lane-branch". Commit 359540319f on claude/msgid15-wins-3784 (rebased on origin/dev 15a48f325f), draft PR https://github.com/rvdbreemen/OTGW-firmware/pull/749, hold until RC1.
<!-- SECTION:NOTES:END -->
