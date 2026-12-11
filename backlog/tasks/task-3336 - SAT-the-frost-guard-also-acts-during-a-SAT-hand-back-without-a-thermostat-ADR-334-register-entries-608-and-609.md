---
id: TASK-3336
title: >-
  SAT: the frost guard also acts during a SAT hand-back without a thermostat
  (ADR-334, register entries 608 and 609)
status: In Progress
assignee:
  - otgw-dev
created_date: '2026-12-09T22:10:39Z'
updated_date: '2026-12-11T00:02:49Z'
labels:
  - sat
milestone: 2.0.0
dependencies:
  - TASK-3036
references:
  - >-
    docs/adr/ADR-334-the-frost-guard-also-acts-during-a-sat-hand-back-when-no-thermostat-is-on-the-bus-amends-adr-294.md
priority: high
ordinal: 1298000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Outcome: while SAT is enabled but has handed the boiler back (outside temperature missing, or the flow hand-back of ADR-333 once TASK-3036 lands) and no thermostat is seen on the bus, the frost guard of ADR-294 acts unchanged: a measured room at or below 6.0 C makes the gateway send CS=30.0 and CH=1 every 30 s until 7.0 C.

Why: Robert chose B on ADR-333 OQ2 (register entry 608) and release 2.0.0 for it (entry 609, DM 1580185659425951898, 12:33 local). Today the guard's owner input is in.otherOwner = satOwnsControlSetpoint() || satFrostUserCsInForce(...) (SATcontrol.ino:2865-2866, origin/dev 56548a581), and satOwnsControlSetpoint() returns satIsEnabled() (SATcontrol.ino:4275-4278), so the guard stays off during every hand-back: a house without a thermostat is unprotected during the outside-temperature hand-back that already ships (bOutsideTempMissing set at SATcontrol.ino:4521-4526).

What to change (ADR-334 Decision Contract, Proposed): only the owner input of satFrostGuardService() (SATcontrol.ino:2853-2869) becomes 'SAT enabled and not handed back' (handed back = state.sat.bOutsideTempMissing or state.sat.bFlowTempMissing), plus the existing user-CS term. Do not change satOwnsControlSetpoint() or its callers in OTDirect.ino (CS expiry skip and thermostat MsgID 1 handling depend on it). Keep every other ADR-294 rule: fixed 6.0/7.0 C (entry 485), measured room sources only (entries 460/461), 60 s boot wait, no action in monitor mode, during a flash or while _sat_releasePending, a thermostat on the bus blocks the guard. Keep sending through satFrostSend() = addCommandToQueue(..., satOwn=true) (SATcontrol.ino:2847-2849), so ADR-179 holds on OT-Direct. When the hand-back ends the guard ends without a CS=0. No new setting, MQTT topic or HA entity.

Dependency: case 2 needs state.sat.bFlowTempMissing, which does not exist on origin/dev 56548a581 (TASK-3036, To Do). Cases 1 and 3-6 can be done first; the flag term is added when TASK-3036 lands.

ADR-334 stays Proposed until these host tests are green on the real code; Robert accepts it afterwards. One cause only: no other frost guard or hand-back change in this task.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test case 1 in tests/test_sat_frost_guard.py, compiled from the real marked block and the real owner wiring: SAT enabled, outside-temperature hand-back (bOutsideTempMissing), no thermostat, room 5.9 C gives ENTER; the same test fails on origin/dev 56548a581 (owner check gives NONE) and passes on the fix, both runs quoted
- [ ] #2 Host test case 2: same as case 1 with the flow hand-back flag (state.sat.bFlowTempMissing, TASK-3036) gives ENTER
- [ ] #3 Host test case 3: same as case 1 with a thermostat seen on the bus gives NONE
- [ ] #4 Host test case 4: SAT enabled and controlling (no hand-back), room 5.9 C gives NONE
- [ ] #5 Host test case 5: guard active, then the hand-back ends: DROP, and no CS=0 is queued
- [ ] #6 Host test case 6: _sat_releasePending set gives no action
- [ ] #7 The existing tests of tests/test_sat_frost_guard.py stay green, and the diff shows no change to satOwnsControlSetpoint() or to its callers in OTDirect.ino
- [ ] #8 Bench by otgw-bench-tester on OTGW32 (OT-Direct master) and on Classic with ESP32-S3: SAT enabled, no thermostat, outside temperature source removed, room fed over MQTT at 5.0 C gives CS=30 and CH=1, at 7.5 C the release; evidence line in the build ledger
- [ ] #9 python evaluate.py --quick shows no new FAIL, python scripts/run_tests.py is green, and the firmware commit carries its own prerelease bump
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Scope guard (architect, 2026-12-09 23:16): the owner input is SAT enabled AND NOT (state.sat.bOutsideTempMissing OR state.sat.bFlowTempMissing), plus the existing user-CS term. Do NOT reuse the wider expression handedBack = state.sat.bOtLinkLost || state.sat.bOutsideTempMissing from satDisable() (SATcontrol.ino:4303, origin/dev 56548a581; bOtLinkLost is set at :4422): the OpenTherm-loss hand-back is outside register entries 608/609, and without an OT link the guard's CS=30 cannot reach the boiler anyway. Recorded as ADR-334 OQ5; not part of this task. Register entries this task rests on: 460, 461, 485, 608, 609 (release 2.0.0).

2026-12-10 otgw-architect: ADR-334 is Accepted (Robert, interactive 08:01 via the BlueFlame session, relayed by the coordinator: "A: Nu accepteren (Recommended)"). The 6 host tests and the bench stay the ACs of this task; the flow case activates only once TASK-3036 (ADR-333, still Proposed: its Sergeant D questions OQ1, OQ4, OQ5, OQ6 are being asked) lands. Open follow-ups kept from the ADR: OQ1 field data on what the boiler does by itself during a hand-back without a thermostat; OQ2 BlueFlame informs Sergeant D.

lane otgw-dev started 2026-12-11, worktree wt-otgw-dev
<!-- SECTION:NOTES:END -->
