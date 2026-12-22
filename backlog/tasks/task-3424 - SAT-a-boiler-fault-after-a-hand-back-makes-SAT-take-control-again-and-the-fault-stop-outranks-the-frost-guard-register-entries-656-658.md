---
id: TASK-3424
title: >-
  SAT: a boiler fault after a hand-back makes SAT take control again, and the
  fault stop outranks the frost guard (register entries 656, 658)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-12T00:04:43Z'
updated_date: '2026-12-22T17:49:25Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
references:
  - >-
    docs/adr/ADR-344-a-boiler-fault-ends-a-sat-hand-back-and-the-frost-guard-stays-off-during-the-fault-stop-amends-adr-333-and-adr-334.md
  - src/OTGW-firmware/SATcontrol.ino
priority: high
ordinal: 1358000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decided by Robert (register entries 656, Q-FAULTORDER2 option A, and 658): a boiler fault that begins after SAT handed the boiler back for a missing outside temperature or flow makes SAT take control again, send CH=0 and CS=10 until the fault clears, and hand back again when the input is still missing then. In a hand-back without a thermostat on the bus and a room at 6 C or lower the fault stop wins and the frost guard stays off; when the fault bit clears and the input is still missing, SAT hands back again and the frost guard acts again (entry 658, reading F of otgw-architect, labelled in the entry). Today satControlLoopRun() returns at SATcontrol.ino:8483 (satRestartStep) before the fault block at :8660-8670, and satFrostOwnerInput() (:2838-2841) is called at :2909 with satOwnsControlSetpoint() and bOutsideTempMissing, with no fault input. ADR-344 (Proposed) amends ADR-333 and ADR-334 and records the decision. Release 2.0.0 (entry 661). The question side of the same points lives in TASK-3386, which changes no SAT behaviour itself. Cites opened by otgw-docs at origin/dev 22a571ae2.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real SATcontrol.ino (compiled from the real source, not a copy), red on origin/dev: after a hand-back for a missing outside temperature a boiler fault appears; SAT takes control again and sends CS=10 and CH=0 every tick while the fault bit is set; the fault clears with the outside temperature still missing; the hand-back goes out again (CS=0, CH=1, MM=T). The same sequence for the flow hand-back (register entry 656)
- [ ] #2 Frost guard in the same fault (entry 658): hand-back, no thermostat on the bus, room at 6 C or lower, fault bit set: the fault stop wins and the frost guard sends nothing; the fault clears with the input still missing: the frost guard acts again as in ADR-334. Either satFrostOwnerInput() (SATcontrol.ino:2838-2841, called at :2909) gets the fault as an input or the order is fixed in satControlLoopRun(); the choice and its reason are in the task notes; host test red on origin/dev, green on the fix
- [ ] #3 ADR-344 (Proposed) is Accepted through the adr-kit gates after Robert's yes, before AC2 is ticked; AC2 stays open until then
- [ ] #4 The existing TASK-3328, TASK-3386 characterisation and TASK-3402 tests that compile SATcontrol.ino stay green (names and counts quoted); python evaluate.py --quick shows no new FAIL; the commit carries its own prerelease bump (bin/bump-prerelease.sh); an esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [ ] #5 Bench run by otgw-bench-tester on that esp32-combo build (how a fault bit is made or replayed on the bench is the bench-tester's call), or a waiver in Robert's own words with the AC text, the risk that stays and a follow-up task id or none; the result is a line in the build ledger and the bench-tester ticks this AC
- [ ] #6 Docs after the build (otgw-docs): the fault-stop sections of docs/sat/firmware-sat-spec.md and the ADR-333 and ADR-334 pointers name the new order; TASK-3386 AC5 and AC8 get their text updated
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created by otgw-docs on the coordinator's order (table signed 2026-12-12). Cites opened by otgw-docs at origin/dev ca016e563 (src identical to 22a571ae2 where noted). Release 2.0.0 by register entry 661. Priority high on the coordinator's order.
<!-- SECTION:NOTES:END -->
