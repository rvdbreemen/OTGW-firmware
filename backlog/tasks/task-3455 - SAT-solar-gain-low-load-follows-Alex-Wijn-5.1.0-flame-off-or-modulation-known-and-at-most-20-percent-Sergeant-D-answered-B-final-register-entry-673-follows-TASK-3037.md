---
id: TASK-3455
title: >-
  SAT solar gain: low load follows Alex Wijn 5.1.0 (flame off, or modulation
  known and at most 20 percent); Sergeant D answered B, final (register entry
  673); follows TASK-3037
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-16T09:21:57Z'
updated_date: '2026-12-22T17:52:21Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
ordinal: 1369000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D answered Q-SOLAR1 with one letter, B, on 2026-12-16 (register entry 673), then asked what the 5.1.0 version does, so B is PROVISIONAL until he confirms. B: solar gain calls the boiler 'doing little' when the flame is off, or when the flame is on and the relative modulation (MsgID 17) is 20 percent or less (5.1.0 solar_gain.py:101-109; 7beaaf5 the same). Our origin/dev looks only at modulation below 20 and ignores the flame (SATcontrol.ino:8104-8106). The flame-duty rule of entry 473 point a (branch sat/id25-principle, commit 5247c37fc, local only) is not ported if B holds. Related: TASK-3037 (MsgID inventory, Done). No code before his confirmation. Release line open: his answer on 2.0.0 or 2.1.0 was not given (the question asked it only for A or C); Robert decides. Plan only; no assignee.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 docs/sat/firmware-sat-spec.md section 7 (line 753, 'modulation under 20 %') and any ADR or doc that states the old rule are updated in the same change
- [x] #2 Release line (2.0.0 or 2.1.0) decided by Robert and set on the task before the port
- [ ] #3 Port on current origin/dev (satUpdateSolarGain, SATcontrol.ino:8104-8106 today): lowModulation = flame off OR (modulation known AND modulation <= 20.0); flame on with no modulation value is not low (5.1.0 solar_gain.py:101-109); keep the extra rule of 10 minutes sustained (no register entry changes it); no new RAM; the flame-duty tracker of 5247c37fc (entry 473 point a) is not ported
- [ ] #4 Old tests/test_sat_solar_gain_*.py updated to the new rule; a new test on the real satUpdateSolarGain code is red on the old code (flame off with modulation above 20 must count as low; modulation exactly 20.0 must count as low; flame on with unknown modulation must not count) and green on the new code; evidence in the Final Summary
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-16: Sergeant D answered B and then, after BlueFlame explained 5.1.0, 'My answer is B' (register entry 673 with its Confirmation, message 1582689190661988473). B is final. The release line (2.0.0 or 2.1.0) is NOT answered; Robert decides. ACs 1 and 2 written before the confirmation were replaced by the two new ACs. No Accepted ADR fixes the 20 percent rule or the below-20 test; docs/sat/firmware-sat-spec.md:753 states it and changes with the port. Agent: Claude (otgw-architect), 2026-12-16.

2026-12-16: release line decided by Robert, interactive in the coordinator session, relayed by the coordinator, his words verbatim: "2.0.0 voor zin ewinst." (typo his; read as: solar gain, 2.0.0). Recorded in register entry 673 (Release addendum, register commit 23c9a9c). It names the release line, not the next beta. AC 2 ticked with this note as evidence. The port has NOT started: it follows after the wave-2 restack, when the coordinator says so. Agent: Claude (otgw-architect), 2026-12-16.
2026-12-16 otgw-dev: the flame-duty tracker of register entry 473 point a (commit 5247c37fc, solar hunks only, tests/test_sat_solar_gain_flame_duty.py) is DROPPED from lane wave2-sat by decision B final (entry 673: Sergeant D answered Q-SOLAR1 with B; entry 473 point a is not taken) and stays local only on the branch sat/id25-principle (bundle backup by the coordinator). The earlier TASK-3038 number in the commit title was a mistake: that task is a docs task. Evidence kept for the record: the port test 6 tests OK on the port, 6 tests red (failures=6) against the SATcontrol.ino of origin/dev b9a916933; tests/test_sat_solar_gain_no_sun.py 4 OK. This task ports B (low load = flame off, or flame on with known modulation at most 20 percent, Alex SAT 5.1.0 solar_gain.py:101-109) and is not started by otgw-dev.
<!-- SECTION:NOTES:END -->
