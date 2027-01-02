---
id: TASK-4070
title: >-
  SAT: Early Stop skips the final heating cycle before a scheduled room setpoint
  drop (Sergeant D proposal, 2.2.0)
status: To Do
assignee: []
created_date: '2027-01-02T14:22:02Z'
updated_date: '2027-01-02T14:54:27Z'
field_updated_at:
  content: '2027-01-02T14:54:27.992Z'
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
- [ ] #1 Design rules agreed with Sergeant D and recorded in the register (entry 735 proposal; entries 736 and 737 Q-ES1/Q-ES2 answers; answers to the follow-up questions Q-ES3..Q-ES6) and in the weekly schedule design PR #759 section 4.6, with Robert's go recorded
- [ ] #2 Early Stop implemented as recorded: with the checkbox on, inside the Early Stop window (the last one duty cycle before the next scheduled switch point: 15 min at 4x, 20 min at 3x; heat pump or hybrid per Q-ES5) SAT fires no heating cycle when the next scheduled room setpoint is lower than the current room setpoint and the flame is off, holding until the switch point; what flame off measures (Q-ES3), the time to the change during pause, override or no next point (Q-ES4) and PWM vs continuous mode (Q-ES5) follow the recorded answers
- [ ] #3 Host tests red on the old code and green on the change for the window boundaries (window opens at switch minus 15/20 min, before it a cycle fires normally), next setpoint lower vs not lower, flame on vs off (a burning cycle is not cut short; no new cycle until the switch point), the 3x and 4x periods, both modes per Q-ES5, the guards (ADR-380 hot water free, ADR-381 frost guard, window pause, SAT off) and interruptions (DHW, pause, override)
- [ ] #4 Bench run by the bench-tester with the evidence per criterion
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02: Sergeant D answered Q-ES1 in two replies to 1588926045762093189, read back by BlueFlame: (15:29 local, 1588927278589546640) If the next schedule is lower than the current and flame is off for less than the time the next schedule change will occur then do not fire the cycle; (15:32 local, 1588927938680590390) The period is fixed and is the duty cycle. E.g 20 minutes if the 3x is selected or 15 minutes if the 4x option is selected. Register entry 736. Then Q-ES2 (1588929033092071426, asked 15:36 local) answered A in 1588932328799993867 (15:49 local): the last 15/20 minutes before the next scheduled switch point are the Early Stop window; inside it SAT fires no cycle when the next setpoint is lower and the flame is off; the skip holds until the switch point (22:20 stays off until 22:30). Register entry 737; design PR 759 section 4.6 updated (commit 6fea1329c). Settled: period fixed = duty cycle (PWM period, SATcontrol.ino:550-559 and :519-527 at 2ca9524: 900 s at 4x, 1200 s at 3x; heat pump/hybrid iHpCycleSeconds 1800-10800 s, open in Q-ES5); window = last duty cycle before the switch point; B (off-time threshold) and C (literal) rejected. Line numbers in entry 736 came from an older tree; entry 737 notes the 2.2.0 numbers. Open, one at a time: Q-ES3 asked 2027-01-02 - what flame is off measures (live CH heating flame, advice; any boiler flame incl. DHW; or recorded cycle ignoring flames shorter than 3 samples, SATcycles.ino:29, :1162-1174); Q-ES4 time to the next change with pause, override, schedule off or no next point; Q-ES5 PWM vs continuous and the period for a heat pump or hybrid; Q-ES6 self-tune counting, defaults and interactions.
<!-- SECTION:NOTES:END -->
