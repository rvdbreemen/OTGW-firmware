---
id: TASK-3336
title: >-
  SAT: the frost guard also acts during a SAT hand-back without a thermostat
  (ADR-334, register entries 608 and 609)
status: Done
assignee:
  - '@otgw-dev'
created_date: '2026-12-09T22:10:39Z'
updated_date: '2026-12-17T13:02:12Z'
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
- [x] #1 Host test case 1 in tests/test_sat_frost_guard.py, compiled from the real marked block and the real owner wiring: SAT enabled, outside-temperature hand-back (bOutsideTempMissing), no thermostat, room 5.9 C gives ENTER; the same test fails on origin/dev 56548a581 (owner check gives NONE) and passes on the fix, both runs quoted
- [x] #2 Host test case 2: same as case 1 with the flow hand-back flag (state.sat.bFlowTempMissing, TASK-3036) gives ENTER
- [x] #3 Host test case 3: same as case 1 with a thermostat seen on the bus gives NONE
- [x] #4 Host test case 4: SAT enabled and controlling (no hand-back), room 5.9 C gives NONE
- [x] #5 Host test case 5: guard active, then the hand-back ends: DROP, and no CS=0 is queued
- [x] #6 Host test case 6: _sat_releasePending set gives no action
- [x] #7 The existing tests of tests/test_sat_frost_guard.py stay green, and the diff shows no change to satOwnsControlSetpoint() or to its callers in OTDirect.ino
- [x] #8 Bench by otgw-bench-tester on OTGW32 (OT-Direct master) and on Classic with ESP32-S3: SAT enabled, no thermostat, outside temperature source removed, room fed over MQTT at 5.0 C gives CS=30 and CH=1, at 7.5 C the release; evidence line in the build ledger
- [x] #9 python evaluate.py --quick shows no new FAIL, python scripts/run_tests.py is green, and the firmware commit carries its own prerelease bump
- [x] #10 Host test on the real code pins the time order of the frost guard: with SAT enabled and no boiler reply since boot the guard does not act (no timer; it ends at the first boiler reply, which evaluates within 5 s); documented as a deliberate limit, not a bug; ADR-334 OQ5 leaves the OpenTherm-loss state out; no register entry touched
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Scope guard (architect, 2026-12-09 23:16): the owner input is SAT enabled AND NOT (state.sat.bOutsideTempMissing OR state.sat.bFlowTempMissing), plus the existing user-CS term. Do NOT reuse the wider expression handedBack = state.sat.bOtLinkLost || state.sat.bOutsideTempMissing from satDisable() (SATcontrol.ino:4303, origin/dev 56548a581; bOtLinkLost is set at :4422): the OpenTherm-loss hand-back is outside register entries 608/609, and without an OT link the guard's CS=30 cannot reach the boiler anyway. Recorded as ADR-334 OQ5; not part of this task. Register entries this task rests on: 460, 461, 485, 608, 609 (release 2.0.0).

2026-12-10 otgw-architect: ADR-334 is Accepted (Robert, interactive 08:01 via the BlueFlame session, relayed by the coordinator: "A: Nu accepteren (Recommended)"). The 6 host tests and the bench stay the ACs of this task; the flow case activates only once TASK-3036 (ADR-333, still Proposed: its Sergeant D questions OQ1, OQ4, OQ5, OQ6 are being asked) lands. Open follow-ups kept from the ADR: OQ1 field data on what the boiler does by itself during a hand-back without a thermostat; OQ2 BlueFlame informs Sergeant D.

lane otgw-dev started 2026-12-11, worktree wt-otgw-dev

2026-12-11 01:30 otgw-dev, units U1-U3 (cases 1 and 3-6), lane lane/task-3336 from origin/dev 1e73f300a. U1 red first: tests/test_sat_frost_guard.py class FrostGuardHandBack (10 tests) on origin/dev: host compile fails 'satFrostOwnerInput identifier not found' (the owner input is not a function yet; the old expression satOwnsControlSetpoint() || userCs gives NONE in an outside hand-back). U2: the owner input moved into the marked satFrostGuard block as satFrostOwnerInput(satOwns, handedBack, userCsInForce) = (satOwns && !handedBack) || userCs. U3: the glue passes state.sat.bOutsideTempMissing (only that flag; bOtLinkLost is NOT used, ADR-334 OQ5; case 2 waits for TASK-3036 bFlowTempMissing). Green: python tests/test_sat_frost_guard.py = 34 OK (24 old + 10 new), 116 s. Mutant (old semantics: return satOwns || userCs): FrostGuardHandBack goes red, 2 FAIL: case 1 'none' != 'enter' (this is the AC1 old-code behaviour), case 5 'drop' != 'none'. Honest limits: the glue satFrostGuardService() is not compiled on the host; its wiring is a source guard (owner function gets satOwnsControlSetpoint(), bOutsideTempMissing, the user-CS term; no bOtLinkLost; DROP branch sends no command). Diff touches only SATcontrol.ino and the test: satOwnsControlSetpoint() body and OTDirect.ino callers untouched (test guards the body). AC2, AC8, AC9 open.

2026-12-11 02:0x otgw-dev: rebased onto origin/dev 4c07ca696 (one banner-conflict round, task-file notes merged), commit 2068f1713, bump beta.594 (origin/dev is beta.593). evaluate.py --quick: exit 0, 111 checks, 104 passed, 0 warnings, 0 failed. tests/test_sat_frost_guard.py after the rebase: see the next note. Open: AC2 (needs the TASK-3036 flag bFlowTempMissing, wired in when that lane lands: owner input then also takes the flow flag), AC8 bench (build slot and bench-tester via coordinator).

Correction: AC9 un-ticked again. It also names the run_scripts gate (python scripts/run_tests.py, the full tests folder); that runs once on the final rebased head overnight on the coordinator's word, not now. evaluate --quick 0 failed and the bump are done; test_sat_frost_guard.py after the rebase = 34 OK.

2026-12-11 02:4x otgw-dev: PUSHED to origin/dev as b2e3ab6dd (code af0d3fd6a, beta.594). Bench (bench-tester on .76, build be68d68, ledger OTGW-field-data/_builds/2.0.0-beta.594+be68d68.md, evidence OTGW-field-data/bench-76/2026-12-11_594_be68d68/, relayed by the coordinator): hand-back without thermostat, room 5.0 simulated through /api/v2/sat/externaltemp: frost guard on CS=30 CH=1, off at 7.5, 2 cycles PASS; SAT healthy: no action over 92 s PASS; SAT off: unchanged PASS; settings 169 keys deep-equal, no crashlog, bootcount 7 to 9. 'git diff --stat be68d681d HEAD -- src/' is empty: the pushed source is identical to the benched build.

Limits recorded from the bench report: (1) 'user CS owns' is evidenced only in the SAT-off variant, because with SAT enabled a user CS cannot be set (409). (2) The debug text 'frost guard on ... SAT off' is stale wording when SAT is enabled in a hand-back; the behaviour is correct; the wording is not changed now (it would change the binary); the coordinator makes it a small separate item. (3) The 6-7 C hold band and a real MQTT publish were not bench-covered. Still open: AC2 (flow case, needs the TASK-3036 flag), AC8 Classic half (not testable on .63 without simulation, question to Robert later), AC9 (full tests folder overnight).

2026-12-11 02:5x otgw-dev: the pushed HEAD b2e3ab6dd was built (2.0.0-beta.594+b2e3ab6, ino.bin sha256 9d7e94bb..., littlefs.bin 69194739..., flash.zip c4f33b06...; the first attempt was stopped by the low-memory reaper, the second finished) and the zip is posted in #alpha-testing (Discord message 1580763392409346048, per the coordinator); the bench-tester wrote the ledger line from the empty 'git diff be68d681d b2e3ab6dd -- src/'. Open ACs: AC2 (flow case, needs the TASK-3036 flag bFlowTempMissing), AC8 Classic half (not testable on .63 without simulation, the coordinator puts it to Robert later), AC9 (full tests folder, overnight on the final head).

2026-12-11 otgw-docs, AC10 added on the coordinator's order (option A of the architect, accepted by the coordinator; source: packet frost_gap_no_boiler_reply_and_ID25_unsupported.md, C:\Users\rvdbr\AppData\Local\OTGW-capture\stable-gate\adr_packets\, local, not committed). The gap, read back by me at origin/dev c75e146a6: bOutsideTempMissing is set at one place only (SATcontrol.ino:4574), after the early return at :4559 for no boiler reply since boot, so from boot until the first boiler reply the owner input of the frost guard counts SAT as the owner and the guard stays off; for the first 30 s (SAT_OT_LINK_LOST_MS) and then in the OpenTherm-loss state, which ADR-334 OQ5 leaves out on purpose (no link, a CS=30 cannot reach the boiler). No timer ends it; the first boiler reply does, and the guard evaluates within SAT_FROST_EVAL_MS (5 s). Option A: accept and document, no code change, no register entry touched (entries 608 and 609 stand as written), ADR-334 is Accepted and its line about the restart hand-back is not edited. Task status unchanged.

2026-12-11 otgw-docs, on the coordinator's order. Robert answered question 3 of 23 (TASK-3336 AC8, the Classic half) interactive 13:56 (the time the answer batch of questions 2 to 9 reached the coordinator; the harness gives no per-answer minute), by picking the option labelled 'A: replay accepteren'. Reading (ours, not his words): the Classic half of AC8 is covered by replay evidence, not by a real boiler and not by wire delivery. NOT a waiver, so there is no waiver line. Evidence: build ledger OTGW-field-data/_builds/2.0.0-beta.601+a8883b7.md, the bench-tester line of 2026-12-11 at 10:46 (frost-guard variant (b), outside temperature missing, no thermostat) on .63 with the lane build: board-executed controller replay of boiler-only frames, PIC TX suppressed, commands shown as trace lines; room 5.0 C gave 'frost guard on' with CS=30 and CH=1 after 1.4 s, two repeats of CS=30, room 7.5 C gave 'frost guard off' with CS=0 once. Correction for the record: that ledger line is labelled 'TASK-3036 AC8', but TASK-3036 has 6 ACs and the content is the TASK-3336 AC8 Classic case. A correcting ledger note line is for the bench-tester or the coordinator; otgw-docs does not touch the ledger. The OTGW32 half of AC8 is the bench on .76 (build be68d68, beta.594 ledger) in the notes above. The Final Summary, when the task closes, must label the Classic half as replay evidence. AC8 is not ticked here: bench ACs are ticked by otgw-bench-tester.

2026-12-11 otgw-bench-tester, AC8 ticked on the coordinator's order after Robert's answer to question 3 (interactive, 'A: replay accepteren'): the Classic half rests on replay evidence, accepted by Robert. OTGW32 HALF: unit .76 (OT-Direct, loopback synthetic boiler, no real boiler or thermostat) on lane build 594+be68d68: SAT enabled, no thermostat, outside temperature missing, room 5.0 C pushed gives 'frost guard on: room 5.0 C <= 6.0 C' with CS=30 and CH=1, CS=30.0 repeated every 30 s, room 7.5 C pushed gives 'frost guard off: room 7.5 C, CS=0' (ledger _builds/2.0.0-beta.594+be68d68.md, bench lines of case 1). CLASSIC HALF: unit .63 (Classic S3, no boiler) on lane build 601+a8883b7, board-executed controller replay of a boiler-only file, PIC TX suppressed, so the commands are OTGW-SIM trace lines and NOT a wire capture: room 5.0 C pushed gives the guard ENTER with CS=30 and CH=1 after 1.4 s, CS=30.0 repeated at +30.0 s and +60.1 s, room 7.5 C pushed gives the release with CS=0 once after 2.8 s (ledger _builds/2.0.0-beta.601+a8883b7.md, the frost-guard line whose label said TASK-3036 AC8; corrected by a note line there: it is TASK-3336 AC8, Classic half). LIMITS that stay: both runs fed the room value over REST (same satHandleExternalTemp path), not by a real MQTT publish; the Classic half has no wire frames; the hysteresis band between 6 and 7 C was not tried; n=1 per unit. Evidence is in the two build ledgers; the AC asked for an evidence line in the build ledger.

2026-12-12 restack with TASK-3036: the frost guard now also opens on a flow hand-back. The glue in satFrostGuardService() passes state.sat.bOutsideTempMissing || state.sat.bFlowTempMissing as the handed-back input of satFrostOwnerInput(); the comment names both. Lane lane/task-3036-r, second commit, on top of the TASK-3036 commit f14e8f3ee (beta.611). Evidence, host side, low priority: tests/test_sat_frost_flow_handback_3336.py on the real control loop, 8 tests OK, including OldCodeGoesRed (the glue as it was before, only the outside flag, does not open the guard on a flow hand-back: the mutant is red), the case that the guard ends without CS=0 when the flow is back, and the time order of AC10 (no CS=30 while no boiler has answered since boot; the first reply with and without an outside temperature); tests/test_sat_frost_guard.py 34 OK with the glue pin now asserting both flags. AC2 and AC10 ticked on that evidence. Not verified: no build, no bench of the flow case (AC8 bench of case 1 is ticked earlier; the flow case is host side only), AC9 stays open until the full sweep and the build.

2026-12-14: evaluate.py --quick passed 107/114 checks, 0 warnings, 0 failures. The 31-file targeted SAT run had 30 passes and one LL-010 failure: test_sat_requested_vs_transmitted.test_lost_link_stop_restart_and_repair_paths_exist still matched the old satDisable(bool persistPid) signature after TASK-3312 added keepPwm. Updated the assertion to the current two-argument signature; the exact test then passed (1 test, 23.4 s). Full scripts/run_tests.py has not been run green; AC9 stays open.

Moved to In Review 2026-12-17 under Robert's rule (interactive 08:45): code landed on dev as dc0a8d61b and af0d3fd6a plus the test realignments 2664868c8 and db9f40ad2; open AC9 waits for a green python scripts/run_tests.py and python evaluate.py --quick on the tip and the check that the firmware commits carry their prerelease bump. Not re-run today.

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Only AC9 (gates) open; frost-guard tests on real control code red on parent and green, bench both halves ticked (Classic by replay accepted by Robert), in beta.635; no Sergeant D question pending (entries 608/609).

2026-12-17 (otgw-architect): AC ticked on the full-suite run sweep_ef2ac90fd_2026-12-17 by otgw-poc-dev: python scripts/run_tests.py -j 2, fresh worktree at origin/dev ef2ac90fd, 12:27 to about 13:59, files 572, passed 570, failed 0, timeout 0, skipped 2, 5544.7 s; the fix commits are ancestors of that base. evaluate.py --quick on ece4d4454 (an ancestor of that base): Failed 0, Health Score 100.0 percent, exit 0. Limit: base ef2ac90fd does NOT contain the 3269 src change (0811b1800); no red-on-old, no live-hook push, no unit run (host only).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code dc0a8d61b, first published beta v2.0.0-beta.635. Host tests run this session by the otgw-architect analysis: tests/test_sat_frost_flow_handback_3336.py: Ran 8 tests in 34.498s / OK (red on old: shown: parent dc0a8d61b^ + test from fix: Ran 8 tests, FAILED (failures=3)); tests/test_sat_frost_guard.py: Ran 34 tests in 37.974s / OK (red on old: recorded: task notes 2026-12-11 (host compile fails satFrostOwnerInput not found on origin/dev; mutant old semantics 2 FAIL); not re-proven here). Open ACs: AC9 ticked (host/doc, evidence below). NOT shown: Gate AC9 (full run_tests.py green on tip, evaluate --quick) must be run by the coordinator, not checked by me. Stale debug wording 'SAT off' in the frost guard line is a noted separate item. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
