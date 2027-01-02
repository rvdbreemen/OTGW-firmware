---
id: TASK-4070
title: >-
  SAT: Early Stop skips the final heating cycle before a scheduled room setpoint
  drop (Sergeant D proposal, 2.2.0)
status: To Do
assignee: []
created_date: '2027-01-02T14:22:02Z'
updated_date: '2027-01-02T15:26:00Z'
field_updated_at:
  content: '2027-01-02T15:26:00.199Z'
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
- [ ] #1 Design rules agreed with Sergeant D and recorded in the register (entry 735 proposal; entries 736, 737, 738 and 739 Q-ES1..Q-ES4 answers; answers to the follow-up questions Q-ES5..Q-ES6) and in the weekly schedule design PR #759 section 4.6, with Robert's go recorded
- [ ] #2 Early Stop implemented as recorded: with the checkbox on, inside the Early Stop window (the last one duty cycle before the next scheduled switch point: 15 min at 4x, 20 min at 3x; heat pump or hybrid per Q-ES5) SAT fires no heating cycle when the next scheduled room setpoint is lower than the current room setpoint and the heating flame is off, holding until the switch point; the heating flame is the live CH flame, satIsFlameOn() && !state.sat.bDhwActive (entry 738): a DHW burn does not block the skip, a very short CH ignition counts as flame on while it burns, the cycle statistics do not decide it; the next change that starts the window is the next scheduled switch point as planned, also during an open-window pause or a keep-until manual override, and with the schedule off or held or no point following within the week there is no Early Stop window (Q-ES4 = A, entry 739); an override period end before the next switch point is not a change; PWM vs continuous mode follows the Q-ES5 answer
- [ ] #3 Host tests red on the old code and green on the change for the window boundaries (window opens at switch minus 15/20 min, before it a cycle fires normally), next setpoint lower vs not lower, heating flame on vs off (a burning CH cycle is not cut short; no new cycle until the switch point), CH flame off with DHW active skips the cycle, a short CH ignition counts as flame on, the 3x and 4x periods, both modes per Q-ES5, the window counted back from the next scheduled switch point during an open-window pause and during a keep-until override, no Early Stop window when the schedule is off, held or no point follows within the week (normal SAT heating), no window after an override period end, the guards (ADR-380 hot water free, ADR-381 frost guard, window pause, SAT off) and interruptions (DHW, pause, override)
- [ ] #4 Bench run by the bench-tester with the evidence per criterion
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2027-01-02: Sergeant D answered Q-ES4 in 1588940700190249022 (15:23:04.016 UTC = 16:23 local, reply op 1588939561164349512) with A (verbatim, one character): the next change is the next scheduled switch point as planned, also during an open-window pause (the paused point applies at closing) or a keep-until manual override (the override ends at that point); schedule off, Hold or no point following within the week means no change and no Early Stop window. B (override period end also a change) and C (only while the scheduler runs alone) rejected. Register entry 739 (OMP-Docs); design PR 759 section 4.6 updated. Reading: override period end before the next switch point is not a change. Open: Q-ES5 (PWM vs continuous and the period per heat source: A same rule both modes, window one duty cycle incl. heat pump/hybrid iHpCycleSeconds 1800-10800 s at SATcontrol.ino:550-559; B always 15/20 min; C only PWM; advice A; concept in OTGW-field-data/_comms/q_es5_early_stop_draft_20270102.md), Q-ES6 (self-tune counting, defaults, interactions).
<!-- SECTION:NOTES:END -->
