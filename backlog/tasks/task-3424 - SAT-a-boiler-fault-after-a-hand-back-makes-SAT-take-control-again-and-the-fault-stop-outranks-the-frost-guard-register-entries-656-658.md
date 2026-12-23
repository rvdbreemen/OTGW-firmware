---
id: TASK-3424
title: >-
  SAT: a boiler fault after a hand-back makes SAT take control again, and the
  fault stop outranks the frost guard (register entries 656, 658)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-12T00:04:43Z'
updated_date: '2026-12-23T06:43:12Z'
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
- [x] #1 Host test on the real SATcontrol.ino (compiled from the real source, not a copy), red on origin/dev: after a hand-back for a missing outside temperature a boiler fault appears; SAT takes control again and sends CS=10 and CH=0 every tick while the fault bit is set; the fault clears with the outside temperature still missing; the hand-back goes out again (CS=0, CH=1, MM=T). The same sequence for the flow hand-back (register entry 656)
- [x] #2 Frost guard in the same fault (entry 658): hand-back, no thermostat on the bus, room at 6 C or lower, fault bit set: the fault stop wins and the frost guard sends nothing; the fault clears with the input still missing: the frost guard acts again as in ADR-334. Either satFrostOwnerInput() (SATcontrol.ino:2838-2841, called at :2909) gets the fault as an input or the order is fixed in satControlLoopRun(); the choice and its reason are in the task notes; host test red on origin/dev, green on the fix
- [x] #3 ADR-344 (Proposed) is Accepted through the adr-kit gates after Robert's yes, before AC2 is ticked; AC2 stays open until then
- [x] #4 The existing TASK-3328, TASK-3386 characterisation and TASK-3402 tests that compile SATcontrol.ino stay green (names and counts quoted); python evaluate.py --quick shows no new FAIL; the commit carries its own prerelease bump (bin/bump-prerelease.sh); an esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [x] #5 Bench run by otgw-bench-tester on that esp32-combo build (how a fault bit is made or replayed on the bench is the bench-tester's call), or a waiver in Robert's own words with the AC text, the risk that stays and a follow-up task id or none; the result is a line in the build ledger and the bench-tester ticks this AC
- [x] #6 Docs after the build (otgw-docs): the fault-stop sections of docs/sat/firmware-sat-spec.md and the ADR-333 and ADR-334 pointers name the new order; TASK-3386 AC5 and AC8 get their text updated
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created by otgw-docs on the coordinator's order (table signed 2026-12-12). Cites opened by otgw-docs at origin/dev ca016e563 (src identical to 22a571ae2 where noted). Release 2.0.0 by register entry 661. Priority high on the coordinator's order.

Defect found and fixed 2026-12-22 by otgw-dev (beta.749), AC2: a boiler fault did not stop the frost guard when the flow hand-back flag stood and the outside temperature was missing. The outside gate of satRestartStep() returned before the flow gate, so bFlowTempMissing stayed set and the guard sent CS=30.0 against the fault stop. Both ways need no thermostat on the bus and a room at 6 C or lower.

Way 1, quiet restart: no valid saved state, a boiler that never answers MsgID 25, an outside temperature that comes only after the 360 s flow grace and goes missing again, then a fault. CS=30.0 goes out every 30 s between the CS=10 of the stop. Way 2, same pass (no restart needed): a flow hand-back stands and the outside temperature goes missing in the same pass that first sees the fault bit. No CS=10 goes out at all: the CS=30.0 of the guard replaces the waiting CS=10 in the command queue. CH=0 does go out.

Fix: one line at the top of the outside gate, a set fault bit clears bFlowTempMissing. It covers both ways, because way 2 is one of the four cases that were red and are green now. The flow gate is unchanged (it clears its own flag). No fault term in the frost guard and no change to satFrostOwnerInput() (ADR-344 Must Not). Register check: rests on entries 606, 623, 629, 639, 656 and 658, release entry 661; no later entry up to 692 changes them.

Evidence (OTGW-field-data/_comms/task-3424-check, red/ green2/ trace.txt). New tests/test_sat_fault_frost_3424.py reads every command that leaves the real queue from the moment the fault bit is seen: both flags, outside back during the fault, flow back during the fault, same pass. Before the fix (c1f61e238) 4 of 4 red, with the fix 7 of 7 green including one mutant per gate and a guard that sends on top of a working stop. After each fault exactly one hand-back follows and a flow hand-back is counted exactly once. Neighbours on 545621fc5: 13 neighbour files and test_sat_loop_branches (24), all green, 223 tests. evaluate.py --quick: 118 checks, 0 failed.

What sets the flow flag again after the fault: the flow gate in satRestartStep(), "state.sat.bFlowTempMissing = true" after satDisable(). It runs in the first pass with the bit clear and a fresh outside temperature. The 60 s age and the 360 s grace from boot are not restarted, so there is no new wait. While the outside temperature is still missing, the outside hand-back goes out instead.

The defect is in the published betas since e3e94c1fb (16 December, first public tag v2.0.0-beta.635). Reproduced on the host only; never reported by a tester as far as we know. It goes into the release notes of this build as a fix. Not proven on the host: a real boiler or PIC, OT-Direct, a BLE room source, the build and the static RAM figure. AC5 (bench or a waiver) and AC6 (docs) stay open.

Evidence per criterion, 2026-12-22 (same report as TASK-3425). First code e3e94c1fb (dev since 2026-12-16, first public tag v2.0.0-beta.635); fix of today 051fa5f40 (beta.749, otgw-dev).

AC1: outside gate :4759-4767, flow gate :4805-4812; tests/test_sat_fault_after_handback_3386.py OutsideGate (3) and FlowGate (3). Red with the SATcontrol.ino of the parent b4c907f26: 6 of 10 failed (run by otgw-dev-2, quoted, not rerun by me). Green, run by me on 051fa5f40 in the stopped SAT run: Ran 10 tests OK.

AC2: one flag: FaultDuringTheHandBackOutranksTheGuard in tests/test_sat_frost_flow_handback_3336.py (9cd6cb56d), Ran 11 tests OK on 051fa5f40 (my run). Both flags: a real defect was found and fixed today. With both hand-back flags set a fault cleared only the outside flag and the frost guard kept sending CS=30.0; second way in: a flow hand-back standing while the outside temperature goes missing in the pass that first sees the fault. Fix 051fa5f40: one line in the outside gate of satRestartStep(), a set fault bit also clears bFlowTempMissing. tests/test_sat_fault_frost_3424.py: 4 of 4 real-code cases red before, 7 of 7 green after (otgw-dev); my runs: Ran 7 tests OK on 051fa5f40 and on 2960171a8. The test counts every command sent from the moment the fault bit is seen. Before: CS=30.0 at 0.2 s, 30 s and 60 s, never CS=10. After: CS=10.0 at 0.02 s, then every 30 s. Architect class A second read of 051fa5f40: not refuted, five claims hold; one LOW older than this commit (SATcontrol.ino:8991 with :4818, quiet restart hand-back, fault during hot water, MM can stay in force), on the coordinator's list, no task. In published betas since beta.635: goes into the release notes as a fix. Not shown on a unit: the both-flags case needs an outside temperature that expires after 1 h, so it stays host proof.

AC3: ADR-344 is Accepted since 2026-12-12 (frontmatter status Accepted in docs/adr/ADR-344-...md, read by me on 16e6e0871; reason line: Robert, interactive 2026-12-12, item 6 A: yes). The description of this task still says Proposed; that sentence is older than the acceptance. Open: AC4 SAT run and build of today's stack, AC5 bench runs 2 and 3 of TASK-3459, AC6 docs.

AC6, checked per part on 5b9005d93 (read-only subagent, lines opened by it; I did not reopen them): spec names the new order: docs/sat/firmware-sat-spec.md:3677 (a fault wins over the outside-temperature and flow hand-backs, before and during them, ADR-344) and :3846 (a fault stop is not a hand-back: the fault clears the hand-back flags), commits a4631c1cd and 8a07c1926. ADR-333 pointer: docs/adr/README.md:838. ADR-334 pointer: docs/adr/README.md:842, under the ADR-334 item at :840 (while a fault stop runs SAT is not handed back, so the guard stays off). TASK-3386 AC5 and AC8 text updated today on Robert's yes (interactive, question 23:31, answer 23:54: 'Teksten bijwerken (Recommended)').

AC5 ticked for the bench-tester on its tick list of 2026-12-23 00:20 (the bench-tester decides the evidence, the keystroke is mine, agreed by the coordinator); typed at 00:19. Ledger OTGW-field-data/_builds/2.0.0-beta.750+16e6e08.md: line 2026-12-22 23:56 (TASK-3459 run 3 part B on .76, OT-Direct, replay, issued not delivered: a fault during the outside-temperature hand-back with the frost guard on: the fault stop takes over, no CS=30.0 for 75 s, after the clear hand-back again and guard on again) and line 2026-12-23 00:14 (run 2 parts B and C on .63, PIC path, replay: B the hand-back ended and the fault stop took over, no CS=0 for 75 s; C guard off, no CS=30.0 for 75 s, hand-back and guard again after the clear). 1 run each, beta.750, no boiler. Not seen: the PWM resume step at the end of C (SAT was in continuous, operating point).

AC4 ticked 01:08. Tests that compile SATcontrol.ino, names and counts: TASK-3328 tests: test_sat_ceiling_paths 9 OK, test_sat_cmd_cache 31 OK, test_sat_loop_branches 24 OK, test_sat_outside_fault_handback_3402 6 OK, test_sat_flow_missing_handback_3036 15 OK (on 5b9005d93; red on 16e6e0871 by the harness File stub, not by this change). TASK-3386 characterisation: test_sat_fault_characterisation_3386 18 OK. TASK-3402: test_sat_outside_fault_handback_3402 6 OK. This task's own: test_sat_fault_after_handback_3386 10 OK, test_sat_fault_frost_3424 7 OK, test_sat_frost_flow_handback_3336 11 OK. Runner: my own sweep_runner.py, which runs each file on its own with python <file>, 4 jobs; scripts/run_tests.py itself did NOT run this set (the full run_tests sweep is the Heap session's run). SAT run on src 16e6e0871, 2026-12-22 23:09 to 23:54, 171 files, and the reruns on tests 5b9005d93 (src equal), ledger OTGW-field-data/_builds/2.0.0-beta.750+16e6e08.md lines 2026-12-23 00:31. evaluate.py --quick on 16e6e0871: 118 checks, 110 passed, 0 failed (ledger line 2026-12-22 23:10). Build: esp32-combo 2.0.0-beta.750+16e6e08 through build.bat, rc 0; log read by me (wt-build-737/build/logs/build-20261222-230344.log): safeboot SUCCESS, 'RAM: 42.9% (used 140476 bytes)', 'Flash: 96.2% (used 2331583 bytes from 2424832)', 'Successfully created ESP32S3 image', 'esp32-combo SUCCESS 00:04:32.205'. Prerelease bumps: e3e94c1fb beta.632 to beta.633, 051fa5f40 to beta.749.

2026-12-23: public in 2.0.0-beta.750, 2026-12-23 07:03. No acceptance criterion ticked from this.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
A boiler fault that begins after a hand-back makes SAT take control again and stop the boiler, and the fault stop outranks the frost guard (entries 656 and 658, ADR-344). Commits e3e94c1fb (beta.633) and the both-flags fix 051fa5f40 (beta.749), in beta.750 = 16e6e0871. AC1, AC2: host tests on the real source, red on the old code and green on the fix: test_sat_fault_after_handback_3386 10 OK, test_sat_fault_frost_3424 7 OK, test_sat_frost_flow_handback_3336 11 OK. AC3: ADR-344 Accepted. AC4: the named tests green with counts in the notes, evaluate 118 checks 0 failed, build rc 0 with the log read. AC5: bench by the bench-tester, ledger 750 lines 2026-12-22 23:56 (.76, fault during the outside-temperature hand-back with the frost guard on) and 2026-12-23 00:14 (.63, fault during the flow hand-back, and with the frost guard on). AC6: spec :3677 and :3846, ADR pointers README :838 and :842, TASK-3386 AC5 and AC8 text updated. Bench limits: replay or simulation, no boiler, 1 run each, issued not delivered on .76. Not shown on the bench: both hand-back flags standing at once (host only, test_sat_fault_frost_3424), the source coming back during the fault (host only), a real boiler in fault.
<!-- SECTION:FINAL_SUMMARY:END -->
