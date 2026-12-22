---
id: TASK-3410
title: >-
  Recount PWM pauses that end in continuous after a burn of 180 s or more, when
  more field data exists (TASK-3392 follow-up)
status: To Do
assignee: []
created_date: '2026-12-11T11:32:29Z'
updated_date: '2026-12-22T23:23:38Z'
labels:
  - sat
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1344000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3392. Robert closed TASK-3392 AC3 and AC4 with the words 'taak 3392: afsluiten' (interactive 12:25 on 2026-12-11, typed in the coordinator chat). The first field count was INSUFFICIENT DATA: 6 units on builds 558 to 584, 46 pauses, 4 with a burn of 180 s or more, 0 of those 4 ended in continuous, all 46 were cold-cutoff pauses (counts recorded in the TASK-3392 notes, not re-run by otgw-docs). The decision line fixed before that count: more than 1 in 4 pauses with a burn of 180 s or more ending in continuous, pooled, at least 3 testers and at least 20 pauses; only then does Q-PWMPAUSE1b go to Sergeant D. This task repeats the count when more pauses exist. Risk that stays until then: how often a pause ends in continuous after a long burn is unknown; the fallback is continuous mode, as before TASK-3255 (ADR-323). Milestone 2.1.0: not part of the 2.0.0 stable gate unless Robert says so.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The count is repeated on units with remote chart data and on tester captures from build beta.540 up, with the method and the decision line of the TASK-3392 notes; the numbers are quoted: units, unit-hours, pauses, pauses with a burn of 180 s or more, how many of those ended in continuous; the coverage gaps and the lost-item caveat are stated again
- [ ] #2 If the decision line is met (more than 1 in 4 of the pauses with a burn of 180 s or more end in continuous, pooled, at least 3 testers and at least 20 pauses) Q-PWMPAUSE1b goes to Sergeant D through BlueFlame, one question per message, and a behaviour task follows only from his recorded answer; if it is not met, the result and the condition for the next recount are noted
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22, from TASK-3392 (Robert, interactive 22:19 approved this wording, and at 23:00 chose that the 12:25 waiver closes TASK-3392, so the wording lives here): field count from remote telemetry of units with a real boiler (not bench or simulation data), read back by us as a field row in TASK-3482; per pause the burn before it, burns of 180 s or more kept, whether the pause ends in continuous; unit-hours and number of pauses quoted. No complaint is not a signal. From beta.750 each write of the saved PWM flag is one telnet line 'SAT: PWM flag saved to flash (pwm=N)'.

Field row: F7 in TASK-3482 (2026-12-23 00:23); window 14 days from the first public beta that carries 16e6e0871 (coordinator); the report gives unit-hours and the number of pauses.
<!-- SECTION:NOTES:END -->
