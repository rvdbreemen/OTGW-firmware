---
id: TASK-3304
title: >-
  SAT simulation: zone gate iZoneCount > 1 skips the first extra room, OFF-zone
  branch unreachable, zone values never time out
status: To Do
assignee:
  - '@otgw-dev'
created_date: '2026-12-07T04:59:36Z'
updated_date: '2026-12-23T06:45:10Z'
labels: []
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1276000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found in TASK-3181 AC1 round 2 (docs/sat/sat-msgid-inventory.md, section Simulation overrides, second reader confirmed, code reading only, origin/dev 4d0d989a6). Scope: the SAT SIMULATION only, no control behaviour. (1) The simulation zone block is gated on iZoneCount > 1 (SATcontrol.ino:6642). iZoneCount counts the extra rooms next to the main room (SATtypes.h:629); with one extra room the simulation synthesises no zone for it and that zone stays inert. The gate still reads like the old meaning (1 = main room only). A settings file without the SATzonecount key keeps 1 (settingStuff.ino:788-794), so upgraded installs commonly run with 1. (2) The branch that skips an OFF zone (SATcontrol.ino:6647) cannot trigger: nothing sets bOff to true. (3) The simulation refreshes iLastUpdateMs of every non-OFF zone on every pass (SATcontrol.ino:6675-6676), so pushed zone values never time out under simulation. Register check (read at register HEAD c4bab33): entries 459, 503, 504 and 512 settle that iZoneCount counts only the extra rooms, default 0, a settings file without the key keeps 1; no recorded decision was found on the simulation gate, on bOff or on the timeout under simulation. The fix is made only after a check of that list; if it touches control behaviour it goes to Sergeant D through BlueFlame first.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The three findings are confirmed or refuted on the then current origin/dev with file:line, each by a host test that fails on the old code (zone count 1 under simulation gives no simulated zone; bOff branch; iLastUpdateMs refresh)
- [ ] #2 Before any change, the entry list above is re-read and the task notes name the entries relied on, or state that no recorded decision was found
- [ ] #3 The fix changes the simulation only; a host test shows the control path with simulation off is unchanged
- [ ] #4 python scripts/run_tests.py on the new test files is green and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22 architect: Q-3304a (should a pushed zone expire under simulation when the pushes stop) is decided by the coordinator as a technical choice: option A. It concerns the simulator only, so it does not go to Sergeant D. After external room-temperature and setpoint pushes stop, the simulation lets that zone expire after iZoneTimeoutS and leaves it out until fresh input arrives. A zone that never received a push keeps its synthetic profile (our reading of the question, which is about pushes that stop). At origin/dev 51b800ee5: the simulation refreshes iLastUpdateMs at SATcontrol.ino:7059, satZoneUsable() checks the timeout at :3896-3901, pushes stamp the time at :3859 and :3878.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).

2026-12-23: code for this task exists on the local branch lane/sat-ctl (f8de849ab, 2026-12-15; branch tip bfe877145). Not landed, not checked against today's dev. No status change.
<!-- SECTION:NOTES:END -->
