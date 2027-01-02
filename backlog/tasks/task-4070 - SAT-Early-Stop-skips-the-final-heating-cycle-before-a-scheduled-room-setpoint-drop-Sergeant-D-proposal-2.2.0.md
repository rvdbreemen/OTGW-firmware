---
id: TASK-4070
title: >-
  SAT: Early Stop skips the final heating cycle before a scheduled room setpoint
  drop (Sergeant D proposal, 2.2.0)
status: To Do
assignee: []
created_date: '2027-01-02T14:22:02Z'
updated_date: '2027-01-02T14:35:11Z'
field_updated_at:
  content: '2027-01-02T14:35:11.135Z'
labels:
  - sat
  - feature
milestone: 2.2.0
dependencies: []
type: feature
ordinal: 3916000
workflow_history:
  - at: '2027-01-02T14:22:54Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Proposed by Sergeant D for the 2.2.0 release in #dev-sat-mqtt on 2027-01-02 15:15 local (message 1588923683416703028, https://discord.com/channels/812969634638725140/1105556725714649128/1588923683416703028; register entry 735; verbatim in OTGW-field-data/_comms/sd_early_stop_1588923683416703028_verbatim.txt). Early Stop checkbox: when the next scheduled room setpoint is lower than the current room setpoint, SAT checks whether the last heating duty cycle occurred within the configured Early Stop period; if so, SAT skips the final heating cycle instead of firing it. Purpose: avoid unnecessary heat input before a scheduled temperature reduction, reducing thermal overshoot and improving efficiency. Design: docs/sat/weekly-schedule-design-2027-01-01.md section 4.6 (PR #759). Open points: what sets the period (Q-ES1 asked), which timestamp counts as occurred within, what skipping does (one firing or hold until the switch point), PWM and continuous mode, hot water and frost guard stay unaffected (ADR-380, ADR-381), self-tune counting, defaults and interaction with manual override, window pause and preheat (TASK-2002).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Design rules agreed with Sergeant D and recorded in the register (entry 735 proposal; entry 736 Q-ES1: next scheduled room setpoint lower than current and flame off for less than the time to the next schedule change -> do not fire the cycle; answers to the follow-up questions) and in the weekly schedule design PR #759 section 4.6, with Robert's go recorded
- [ ] #2 Early Stop implemented as recorded: with the checkbox on, when the next scheduled room setpoint is lower than the current room setpoint and the flame has been off for less than the time until the next schedule change, SAT fires no heating cycle; the hold until the change (Q-ES2), what flame off measures, the time to the change during pause/override/no next point and PWM vs continuous mode follow the recorded answers
- [ ] #3 Host tests red on the old code and green on the change for both conditions, the boundary (off-time equal to the time to the change), the switch point, the guards (ADR-380 hot water free, ADR-381 frost guard, window pause, SAT off) and interruptions (DHW, pause, override)
- [ ] #4 Bench run by the bench-tester with the evidence per criterion
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02: Sergeant D answered Q-ES1 in two replies to 1588926045762093189, read back by BlueFlame: (15:29 local, 1588927278589546640) If the next schedule is lower than the current and flame is off for less than the time the next schedule change will occur then do not fire the cycle; (15:32 local, 1588927938680590390) The period is fixed and is the duty cycle. E.g 20 minutes if the 3x is selected or 15 minutes if the 4x option is selected. Register entry 736 (OMP-Docs); design PR 759 section 4.6 updated. Settled: no user setting for the Early Stop period; fixed duty-cycle period = PWM period 3600 / cycles per hour (SATcontrol.ino:546-558; satGetMaxCyclesPerHour() :515-521 -> 1200 s at 3x, 900 s at 4x; heat pump or hybrid uses iHpCycleSeconds 1800-10800 s, open in Q-ES5); trigger = next scheduled setpoint lower than current AND flame off for less than the time to the next schedule change -> do not fire the cycle; the moment that counts is flame-off time/off-duration. Open, asked 2027-01-02 as Q-ES2: how the duty-cycle period combines with the time to the change - A window = last 15/20 min before the next change (advice), B threshold on flame-off time < 15/20 min, C literal off-duration < time-left (15/20 min only the PWM period). Next: Q-ES3 what flame off measures (CH flame bit vs recorded cycle vs raw flame incl. DHW); Q-ES4 time to next change with pause/override/schedule off/no next point; Q-ES5 PWM vs continuous and heat-source period; Q-ES6 self-tune counting, defaults and interactions.
<!-- SECTION:NOTES:END -->
