---
id: TASK-4070
title: >-
  SAT: Early Stop skips the final heating cycle before a scheduled room setpoint
  drop (Sergeant D proposal, 2.2.0)
status: To Do
assignee: []
created_date: '2027-01-02T14:22:02Z'
updated_date: '2027-01-02T15:21:03Z'
field_updated_at:
  content: '2027-01-02T15:21:03.032Z'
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
- [ ] #1 Design rules agreed with Sergeant D and recorded in the register (entry 735 proposal; entries 736, 737 and 738 Q-ES1/Q-ES2/Q-ES3 answers; answers to the follow-up questions Q-ES4..Q-ES6) and in the weekly schedule design PR #759 section 4.6, with Robert's go recorded
- [ ] #2 Early Stop implemented as recorded: with the checkbox on, inside the Early Stop window (the last one duty cycle before the next scheduled switch point: 15 min at 4x, 20 min at 3x; heat pump or hybrid per Q-ES5) SAT fires no heating cycle when the next scheduled room setpoint is lower than the current room setpoint and the heating flame is off, holding until the switch point; the heating flame is the live CH flame, satIsFlameOn() && !state.sat.bDhwActive (entry 738): a DHW burn is not a heating flame and does not block the skip, a very short CH ignition counts as flame on while it burns, the cycle statistics do not decide it; the time to the change during pause, override or no next point (Q-ES4) and PWM vs continuous mode (Q-ES5) follow the recorded answers
- [ ] #3 Host tests red on the old code and green on the change for the window boundaries (window opens at switch minus 15/20 min, before it a cycle fires normally), next setpoint lower vs not lower, heating flame on vs off (a burning CH cycle is not cut short; no new cycle until the switch point), CH flame off with DHW active skips the cycle, a short CH ignition counts as flame on, the 3x and 4x periods, both modes per Q-ES5, the guards (ADR-380 hot water free, ADR-381 frost guard, window pause, SAT off) and interruptions (DHW, pause, override)
- [ ] #4 Bench run by the bench-tester with the evidence per criterion
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02: Sergeant D answered Q-ES3 in 1588938922027786332 (15:16:00.069 UTC = 16:16 local, reply op 1588933839785296068) with A (verbatim, one character; BlueFlame-ack 1588939132846084157): only the heating flame counts; a hot-water burn is not a heating flame, so during DHW the heating flame is off and no heating cycle starts in the window; a very short heating ignition counts as the flame being on while it burns. Register entry 738 (main 486861a, pointer dev 01af32f30); design PR 759 section 4.6 updated. Implementation reading: live CH flame satIsFlameOn() && !state.sat.bDhwActive (SATcontrol.ino:3762-3766; :1600, :1649, :1807; bDhwActive SATtypes.h:290; dhwFlame note :2142-2144), not the cycle statistics (SATcycles.ino:29, :1162-1174). Q-ES4 (how the time to the next change is determined during pause, manual override, schedule off, held or no next point) posted by BlueFlame as 1588939561164349512 (16:18 local, reply op 1588938922027786332; clock 2027-01-03 16:18): A schedule as planned (next scheduled switch point; no window when schedule off/held/no next point; advice), B first effective change incl override period end, C only while the scheduler runs alone. Open: Q-ES4, Q-ES5 PWM/continuous and heat-source period, Q-ES6 self-tune counting/defaults/interactions.
<!-- SECTION:NOTES:END -->
