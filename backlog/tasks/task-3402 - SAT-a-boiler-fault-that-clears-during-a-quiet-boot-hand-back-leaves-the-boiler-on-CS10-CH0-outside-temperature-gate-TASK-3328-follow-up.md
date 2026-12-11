---
id: TASK-3402
title: >-
  SAT: a boiler fault that clears during a quiet boot hand-back leaves the
  boiler on CS=10 CH=0 (outside-temperature gate, TASK-3328 follow-up)
status: To Do
assignee: []
created_date: '2026-12-11T07:56:08Z'
updated_date: '2026-12-11T08:05:21Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1336000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by the architect's second-read review of the TASK-3036 lane, which showed the same pattern in the flow gate; the outside-temperature gate on origin/dev has it too. Found by reading the code, not yet run on dev. Sequence (SATcontrol.ino at origin/dev c75e146a6, last changed by af0d3fd6a): (1) at a restart without a valid restored state SAT hands the boiler back and sets _sat_quietHandedBack = true (:4547; the flag means the hand-back is on the bus and SAT has sent nothing of its own since, declared at :4502); (2) a boiler fault appears while the outside temperature is still missing: in the outside gate the fault bit makes the pass return false (:4567), so satControlLoopRun() runs the fault stop and sends CS=10 and CH=0 every tick (:8656-8670), which is something of SAT's own, yet the quiet flag stays true; (3) the fault clears while the outside temperature is still missing: the gate reaches 'if (!_sat_quietHandedBack)' (:4570), skips satDisable() because the flag is still true, and only sets bOutsideTempMissing and narrates 'boiler handed back'. CS=0, CH=1 and MM=T never go out, so the boiler stays on CS=10 and CH=0 until an outside temperature is fresh, and the narration is false. The relayed line numbers of the coordinator (fault stop :8727-8738) do not match this file at c75e146a6; the numbers above were read there on 2026-12-11. Register entries 606, 623, 625 and 629 (the fault wins, then the hand-back; cited by number only). Packet: C:\Users\rvdbr\AppData\Local\OTGW-capture\stable-gate\adr_packets\TASK-3036_second_read_review.md (local, not committed). Owner: not assigned; firmware task, needs a build, a bump and a bench run through the coordinator (only the bench-tester flashes).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Host test on the real SATcontrol.ino (compiled from the real source, not a copy): a restart without valid restored state with the outside temperature missing hands the boiler back quietly, a boiler fault appears, the fault clears while the outside temperature is still missing; the test expects CS=0, CH=1 and MM=T to be queued within one control pass after the clear; red on origin/dev c75e146a6 and green on the fix, both runs quoted
- [ ] #2 Fix so that the hand-back is sent when the fault clears and the narration is true: either the fault stop clears the quiet flag when it sends its own commands, or the gate no longer relies on the flag after a fault; the choice and its reason are in the task notes, no other behaviour changes
- [ ] #3 The existing TASK-3328 tests and the other tests that compile SATcontrol.ino stay green (names and counts quoted)
- [ ] #4 python evaluate.py --quick shows no new FAIL, the tests folder is green, and the firmware commit carries its own prerelease bump
- [ ] #5 Bench or replay evidence from the bench-tester through the coordinator (fault at power-up with the outside temperature missing, fault clears, CS=0 CH=1 MM=T on the wire), or a waiver in Robert's own words with the AC text, the risk that stays and a follow-up id
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-11 otgw-docs, on the coordinator's order, source: architect correction of F1 in the updated packet C:\Users\rvdbr\AppData\Local\OTGW-capture\stable-gate\adr_packets\TASK-3036_second_read_review.md (local, not committed), lines read back by me at origin/dev a7903df0f. Per board: (PIC) a CS= of 8 C or more expires unless it is repeated (SATcontrol.ino:2824-2827, the comment on a CS= from someone else: it expires on both boards unless it is repeated; the boot comment at :4486-4488: the PIC keeps SAT's last CS for about a minute, entry 129), and CH= only counts while a CS override is active. So on a PIC board the stale fault stop lasts about a minute after the last CS=10, then the thermostat's setpoint passes again; the hand-back commands still never go out and the narration is still false. (OT-Direct) SAT's CS override does not expire while SAT is enabled (OTDirect.ino:2976-2982, comment 'While SAT owns the setpoint the override stays; SAT itself clears it on satDisable()'), so CS=10 stays stuck for as long as the outside temperature stays missing. Priority stays high because of OT-Direct; on the PIC it is minor.

Test harness limit for AC1: the host harness boiler model does not model CS expiry, so a red run there overstates the PIC case (it shows a stuck CS=10 where the PIC lets it lapse after about a minute). AC1 must say per board what it proves: the missing CS=0, CH=1, MM=T command is proved on both; the stuck setpoint is proved for OT-Direct only, and the bench or replay evidence of AC5 should be on an OT-Direct unit.
<!-- SECTION:NOTES:END -->
