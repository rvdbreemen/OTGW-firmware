---
id: TASK-3571
title: >-
  Master mode: Push setpoint and Follow thermostat setpoint work in OT-Direct
  master mode (thermostat as setpoint dial)
status: In Progress
assignee:
  - otgw-poc-dev
created_date: '2026-12-18T10:28:53Z'
updated_date: '2026-12-26T07:45:23Z'
field_updated_at:
  content: '2026-12-26T07:45:23.754Z'
labels:
  - ot-direct
  - sat
milestone: 2.0.0
dependencies:
  - TASK-1728
priority: high
ordinal: 1465000
workflow_history:
  - at: '2026-12-24T12:56:54Z'
    checked: {ac: [1, 3, 4]}
  - at: '2026-12-26T07:45:23Z'
    checked: {ac: [2]}
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
In OT-Direct master mode the thermostat works as a setpoint dial: Push setpoint shows the SAT setpoint on the thermostat by answering its reads of MsgID 9 and 100, and Follow thermostat setpoint adopts the setpoint the user dials, while the gateway keeps control of the boiler. The proposal came from a tester. Robert decided to build it for 2.0.0 (Discord #beta-testing and interactive 2026-12-18 12:29, see the notes); TASK-3567, which made master mode ignore the thermostat, is closed as superseded.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Without a thermostat, in OT-Direct master mode, TT= and TC= write MsgID 16 and 100 to the boiler and TT=0 or TC=0 ends that (TASK-500, ADR-360 point 2).
- [x] #2 After the switch of ADR-376, without a new command from SAT or the user, the gateway sends no frames of its own, Push setpoint shows the SAT setpoint on the thermostat, and Follow thermostat setpoint adopts a dialled setpoint. Host test on the real code of TASK-1728. The first part is red on the code before it (beta.813); Push and Follow were already right there, in master mode, and stay right.
- [x] #3 After that switch the control setpoint and CH state that SAT set stay in force, and an override that was written to the boiler is released, so that the thermostat's own MsgID 16 reaches the boiler unchanged. Shown by the host tests of TASK-1728, named in the notes.
- [x] #4 A new ADR (Proposed via adr-kit, amends ADR-223 and ADR-241, touches ADR-066) records what served means (signal and timeout), what happens to a pending write of MsgID 16 and 100 when a thermostat appears or disappears, and whether a user TC= set while no thermostat was served becomes answer state; Robert accepts it after a second reader before the code of AC2 lands
- [ ] #5 Host tests are red on the current code and green on the fix, and the same tests show PIC and OT-Direct gateway mode unchanged; python evaluate.py --quick shows no new FAIL
- [ ] #6 One Opus refute review of the firmware change; findings fixed or accepted with a reason
- [x] #7 Bench by otgw-bench-tester on .76 (OT-Direct, master mode, no thermostat, at most 60 minutes): TT= and TC= still write MsgID 16 and 100 to the boiler side and TT=0 ends it, so a unit without a thermostat behaves as before; evidence line in the build ledger
- [ ] #8 Field: on a named public beta that carries TASK-1728 a unit without a thermostat at the start gets one later. It runs gateway mode after that, Push shows the SAT setpoint, Follow adopts a dialled setpoint, and MsgID 16 on the boiler does not alternate between two values. Read back from remote telemetry or a capture and quoted in the notes. No complaint is not a signal. Field row in TASK-3482.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Sources, no work started: a tester, on Discord (proposal: the thermostat works as a setpoint dial in master mode). Robert decided in TASK-3567: interactive 2026-12-18 10:13 'Nee, in master mode mag een thermostaat volledig genegeerd worden.' and interactive 2026-12-18 11:22 'Besluit blijft, 3567 door' (quoted as relayed by the coordinator). This task stays a proposal until Robert asks for it.

How master mode answers the thermostat today (origin/dev 84931bdbf, src/OTGW-firmware/OTDirect.ino): handleMasterModeSlaveFrame at :3711 answers a thermostat READ from the boiler cache: READ_ACK when the id is cached, Unknown-DataID when the boiler's last answer for it was Unknown-DataID (getUnknownCount), else Data-Invalid (TASK-1808). A thermostat WRITE is acknowledged with WRITE_ACK and stored in the write cache (MsgID 16 via updateWriteCache) and logged as a T frame through bridgeFrameToParser.

MsgID 9 (TrOverride) and 16: the remote-override answer otdRemoteOverrideReply (OTDirect.ino:1964) is used in gateway mode only (replyToThermostat). In master mode a thermostat READ of ID 9 is answered from the boiler cache, so with a boiler that answers Unknown-DataID for ID 9 the thermostat gets Unknown-DataID (tester capture: 55 of 55 ID 9 reads). TC= in master mode (setRemoteOverride, OTDirect.ino:3354) writes MsgID 16 and 100 to the boiler through the queue and tells the thermostat nothing. The master-mode relay (otdMasterRelaysWrite, :2349-2357) excludes IDs 1, 16 and 24.

What the proposal would need (not designed): a master-mode reply for ID 9 that carries the SAT setpoint (like otdRemoteOverrideReply does in gateway mode), and the follow path (satOnThermostatSetpoint, called from OTGW-Core.ino for a thermostat WRITE of ID 16) kept active in master mode. TASK-3567 switches both off in master mode and disables the two toggles with the hint 'Needs gateway mode'; this task would revert that for master mode. Needs Robert's decision and a design check against the OpenTherm specification (5.3.9, 5.3.10) first.

2026-12-18 otgw-architect, on the coordinator's order (12:32 and 12:33). DECISION CHANGED, work moved here from TASK-3567 (closed as superseded). Robert, Discord #beta-testing: "I agree with this. Let's keep the follow option and push option. Follow his suggestion." and interactive in the coordinator CLI 12:29: "2.0.0: opties werken in master". This replaces his 10:13 and 11:22 decisions quoted above (master mode ignores the thermostat completely): they no longer apply, the task is no longer only a proposal, the label needs-maintainer-ok is removed because Robert released it, milestone 2.0.0, priority high, assignee otgw-poc-dev. Scope from otgw-poc-dev (12:33): (a) master mode READ 9 and 100 answered via otdRemoteOverrideReply like gateway mode; (b) TC= in master answer state only while a thermostat is served, else today's 16 and 100 write; (c) onThermostatMsgID16 release rule in the master WRITE 16 branch; (d) Follow proven by a test, the path is already live; (e) the grey-out code is not shipped. The ACs below carry these points plus the ADR (point b), the Opus review and the bench.

2026-12-18 otgw-poc-dev, lane wt-poc-3571 (branch lane/poc-3571-master-push-follow, local only). Shared write-cache for MsgID 16 in master mode, from code reading, NOT verified on hardware: TC= in master calls enqueueWriteCommand(16) which does updateWriteCache(16, TC value) and setOverride (OTDirect.ino enqueueWriteCommand, :3112-3128 at 3a90807fc), and the thermostat's own WRITE 16 does updateWriteCache(16, thermostat value) in handleMasterModeSlaveFrame (:3764). One slot, two writers, and the scheduler refreshes whatever is in it: probable cause of the 21.0 / 16.0 alternation on the boiler in the tester's capture. Open point (b) of this task removes the TC= write while a thermostat is served.

PIC parity of the no-override reply (host test a4, master READ 9 with a boiler Unknown-DataID answers READ_ACK 0): other-projects/otgw-6.8/gateway.asm:2941-2945 MessageID9: on a response, if OverrideReq is set go to MsgID9Change; else if MsgUnknown (byte1 bit 5, defined at :298: Data-Invalid or Unknown-DataID) go to MsgID9Change; else return (boiler READ_ACK passes). MsgID9Change (:2946-2952) turns the message into an acknowledgement with the data bytes setpoint1/setpoint2, or 0 when OverrideClr. MessageID100 :3293-3299 has the same shape (OverrideReq or MsgUnknown to MsgID100Change, which acks with the RemOverrideFunc flags). Our gateway-mode helper otdRemoteOverrideReply (OTDirect.ino:1964, TASK-1718) already implements this; master mode now calls the same helper.

RED then GREEN, host test tests/test_otd_master_override_3571.py (real buildOTResponse, otdRemoteOverrideReply block and handleMasterModeSlaveFrame cut from OTDirect.ino against stubs). RED on origin/dev ffb8800da: Ran 10, failures 6 (a1 READ 9 with active TC=21.0 answered Unknown-DataID instead of READ_ACK 0x1500; a2 override must beat a boiler value; a3 READ 100 got Data-Invalid instead of the flags; a4 no override and boiler Unknown gave Unknown instead of READ_ACK 0; a5 clear-pending answer; c1 thermostat WRITE 16 does not call onThermostatMsgID16), 4 green controls. GREEN with the first fix (a: master READ branch passes through otdRemoteOverrideReply and sets bMsgId9Answered as replyToThermostat does; c: master WRITE 16 calls onThermostatMsgID16): Ran 10, OK. Not covered by that host test: part b (TC= boiler write), the real bus timing, a real thermostat. Logs are local (OTGW-field-data/_comms/task-3567).

Superseded work kept, not pushed: TASK-3567 as built (grey-out: SAT satThermostatServed gate, TC=0 on the gateway-to-master edge, UI toggles disabled with 'Needs gateway mode', i18n key in nl, de, el) is on lane/poc-3567-master-thermostat in worktree wt-poc-3567 (uncommitted) and as a patch in OTGW-field-data/_comms/task-3567/grey-out-branch_wt-poc-3567.patch.

2026-12-19 otgw-poc-dev, lane wt-poc-3571 rebased onto origin/dev 4be94b44d (uncommitted). SAT register: Robert's decision 2026-12-18 12:29 (interactive) that Push setpoint and Follow thermostat setpoint work in master mode is entry 685 (register main 8c11f78); entries 14, 16 and 286 were read by the Opus reviewer and agree. ADR-360 (accepted interactively by Robert 2026-12-19 12:55 as relayed by the coordinator; architect finalising) is the contract for (b).

Built as coded: (a) master READ 9 and 100 through otdRemoteOverrideReply with the gateway-mode arguments plus bMsgId9Answered; (c) master WRITE 16 calls onThermostatMsgID16; (b) served = state.otd.bThermostatConnected AND otThermostatSeen (F1: resetTransientState clears Seen but not Connected, so the flag alone could stay true for good after GW=R or a mode switch; found by reader2, test b13 red on the lane without the Seen term, green with it). setRemoteOverride writes MsgID 16 and 100 only while no thermostat is served (TASK-500 behaviour kept); a TT= or TC= set while served is answer state only; not served to served with a written override drops the writes, restores the room value, sends one WRITE 100=0 and restarts the accept counters (otdRemoteWriteStep each loopOTDirect pass); a lost thermostat clears the override (A3, unchanged); BS= and MQTT room_setpoint deferral run only while the override is actually written.

Evidence (logs local in OTGW-field-data/_comms/task-3567): tests/test_otd_master_override_3571.py RED 6 of 10 on origin/dev ffb8800da, GREEN 10 of 10; tests/test_otd_master_override_write_3571.py RED 8 of 12 on old code (4 controls), GREEN 16 of 16 now (b13 F1 red then green; b15 A3 through the real checkThermostatTimeout: connect, set while served, 4 s without a frame, override cleared, nothing written; b16 real connect then the edge step). Existing harnesses: 12 of the 96 OTD test files broke on missing stubs (baseline on clean origin/dev passes them); stubs added to 9 harness files plus tt_pic_parity cuts; one expectation moved on purpose in test_otd_overrides_remote_json.py: a master TT= that is answer state only (served) is listed under overrides.remote and counted once, the written case keeps its old assertions (Opus reviewer: accepted against ADR-360 point 1, no old assert weakened). After the rebase the 11 touched or new OTD test files are green (OTD_touched_rerun_20261219.txt).

Opus refute review (class A, no code defect): PIC parity for the no-override Unknown-DataID answer holds (other-projects/otgw-6.8/gateway.asm :2941-2952 MessageID9, :3293-3299 MessageID100, MsgUnknown :298). Known and accepted: for up to 1 s after a thermostat returns, frames are answered at once but bThermostatConnected only turns true at the next checkThermostatTimeout tick, so a written override is also answered on MsgID 9 and 100 until otdRemoteWriteStep releases the writes (harmless, the release rule still undoes the writes; the 1 s window has NO test). If the command queue is full at the edge the one WRITE 100=0 is dropped, as the existing TT=0 path already does (boiler keeps stale flags on ID 100, low impact). Until the first 60 s poll after boot or GW=R a thermostat now reads READ_ACK 0 on ID 9 and 100 where it used to read Data-Invalid.

NOT verified: no build and no hardware run yet; part (c) test only proves the call is wired (onThermostatMsgID16 is stubbed in the host test, the release rule itself is covered by tests/test_otd_tt_pic_parity.py); BS= and MQTT gates are checked by source regex only (b12); the 1 s window; SAT sweep, evaluate.py --quick and full run_tests.py still to run. Cause of the 21.0 and 16.0 alternation on the tester's boiler stays an open bench question (shared write cache slot of MsgID 16 is code reading only; the architect notes SAT's own TC= is event driven and names satResetCmdCache as another candidate).

2026-12-22 otgw-dev: AC10 split on the coordinator's order (03:57), because the bench unit .76 has no thermostat. Basis, Robert, interactive CLI, 2026-12-16 22:28: 'Push zo veel mogelijk taken naar een beta toe, als dan alleen nog een bench test of field data blokkeert om af te ronden. Dan heb je mijn toestemming om de AC aan te passen, wacht op Remote Telemetry te wachten en taak in Review te zetten en dagelijks even te checken of er dat binnekomt waarmee de AC bevestigd wordt.' Original text of AC10: 'Bench by otgw-bench-tester on an OT-Direct unit in master mode with a thermostat (run of at most 60 minutes): Push shows the SAT setpoint on the thermostat, Follow adopts a dialled setpoint, MsgID 16 on the boiler no longer alternates; evidence line in the build ledger. Longer evidence comes from remote telemetry (field row in TASK-3482)'. After the B2 bench run the task goes to In Review, not Done.

2026-12-22 otgw-dev, host tests on the B2 stack (e02d4252f plus this change), one at a time, 03:57 to 03:59. New tests/test_otd_master_dial_3571.py: 16 of 16 OK on the fix; on the old OTDirect.ino 5 failures and 2 skipped (mutants that need the new code). The red cases: the boiler still gets 21.0 (1500) next to the thermostat's own 16.0 (1000), and the override is not released by the thermostat's write. The 12 other OTD files are OK: gateway_alt_slots 14 (1 skipped), master_empty_slot 8, master_override 10, master_override_write 16, master_tset_expiry 4, mode_change_keeps_state 8, mode_live_apply 7, mode_switch_queue_reset 8, overrides_remote_json 6, pic_float 19, tt_pic_parity 52, boot_frames 6. Not run yet: build, bench, evaluate --quick on the final commit.

2026-12-22: Sergeant D was told on 2026-12-18 in #dev-sat-mqtt; the coordinator read it back today and did not look for a reply. The 'Open' line of register entry 685 is only out of date on this point.

2026-12-22 second read by otgw-architect (reading only, on the diff on e02d4252f): no code defect against ADR-360 and register entry 685. Two out-of-date comments in OTDirect.ino fixed. Known effect, accepted in ADR-360 and without a test: in the window of up to 1 s before 'served' turns true, the thermostat's own write of MsgID 16 can already be in the schedule slot; otdRemoteWriteStep() then calls otdReleaseRemoteWrites(), which clears that slot, so the boiler gets the thermostat's value only at its next write of MsgID 16.

2026-12-22 otgw-dev: AC10 met, ticked on the coordinator's order after the bench-tester confirmed the ledger line (OTGW-field-data/_builds/2.0.0-beta.721+7f05264.md line 59, 06:49). Unit .76, 2.0.0-beta.721+7f05264, OT-Direct in master mode, no thermostat and no boiler, 06:30 to 06:40, SAT off during the commands. TT=20.5 gave R90101480 and R10640303; TC=20.5 gave R90101480 and R10640101; TT=0 and TC=0 each gave R10640000, no new R90101480, and slot 16 was cleared. SAT on again, settings diff empty, no crashlog. Raw logs: OTGW-field-data/bench-76/b2/ac10/telnet_ac10.raw and telnet_ac10_b.raw. Limits: without a boiler the unit repeats no writes (OTDirect.ino:2863), so the absence of R90101480 after TT=0 is no proof by itself. The overrides list never shows MsgID 100, because it is not in that table (OTDirect.ino:947-957). 'Behaves as before' rests on the control cases b1 and b4 of tests/test_otd_master_override_write_3571.py, not on a bench run of an older build. AC11 (field) stays open.

2026-12-23 (otgw-heap): test/host/test_override_reply.py did not compile since 3d29236ce of this task: loopOTDirect() now calls otdRemoteWriteStep() and this harness had no stand-in for it (error C3861: identifier not found; all 4 suites red). OTDirect.ino on origin/dev 1043831e7 differs from the tested tree only in its version stamp. Green with a one-line stand-in in test/host/test_override_reply.cpp: 4 of 4 suites. Tests only, no change to the firmware.

2026-12-24: new criteria after ADR-376 (always gateway mode as soon as there is a thermostat). Robert, interactive in the otgw-docs session, answer read 01:00: "Ja, herschrijven (Recommended)". Numbers, old to new: 2 to 1, 4 to 2, 5 to 3, 7 to 4, 8 to 5, 9 to 6, 10 to 7 (ticked, bench without a thermostat), 11 to 8. Removed: 1 and 3 (ADR-376 point 10 removes that master mode code) and 6 (that code is not on dev). Older notes and ledger lines use the old numbers. The task now depends on TASK-1728.

Old text of AC1: In OT-Direct master mode a thermostat READ of MsgID 9 (TrOverride) and 100 (flags) is answered through otdRemoteOverrideReply with the same state arguments as in gateway mode, so Push setpoint shows the SAT setpoint on the thermostat (host test red first on the current code, where the answer comes from the boiler cache or is Unknown-DataID)

Old text of AC2: A TC= or TT= override in master mode is answer state only while a thermostat is served (signal and timeout as decided in the ADR of AC7); with no thermostat served it keeps today's write of MsgID 16 and 100 to the boiler (TASK-500). A pending write is handled as the ADR says when a thermostat appears or disappears

Old text of AC3: The release and accept rule onThermostatMsgID16 (PIC roomsetptdiff parity) also runs in the master mode WRITE 16 branch, so the thermostat's own write of MsgID 16 releases or accepts the override as in gateway mode and the two writers no longer share one write-cache slot (host test red first; the 21.0/16.0 alternation of the tester's capture is the case)

Old text of AC4: Follow thermostat setpoint adopts the setpoint dialled on the thermostat in master mode: a host test on the existing path (the master handler logs the thermostat frame as T, OTGW-Core.ino feeds satOnThermostatSetpoint) shows it; no firmware change is expected for this AC

Old text of AC5: The gateway keeps control of the boiler: with Push and Follow on in master mode the control setpoint and CH state that SAT sends to the boiler are unchanged compared with today (host test), and a master mode unit without a thermostat behaves as today

Old text of AC6: The grey-out code of TASK-3567 (satThermostatServed gate in SAT, disabled toggles in the web UI) is not shipped: branch lane/poc-3567-master-thermostat stays local and unpushed, and Push and Follow stay switchable in master mode

Old text of AC11: Field: a unit with a thermostat in OT-Direct master mode on a named public beta that carries this code: Push shows the SAT setpoint on the thermostat, Follow adopts a dialled setpoint, and MsgID 16 on the boiler no longer alternates between two values (21.0/16.0 in the tester's capture); read back from remote telemetry or a tester's capture and quoted in the notes. No complaint is not a signal. Field row in TASK-3482

2026-12-24 otgw-docs: AC1 is met: tests/test_otd_master_override_write_3571.py 16 OK on eab86695c (b1 writes MsgID 16 and 100, b4 ends it), and the bench of AC7 on an OTGW32 (ledger 2.0.0-beta.721+7f05264, 06:49).

AC3 is met by tests/test_otd_late_thermostat_1728.py, 37 OK on eab86695c, red on beta.813 (23 of 37 failed, _evidence/task-1728/red_base813.log). The control setpoint and CH state of SAT stay: test_sat_values_and_the_stored_sw_hold_from_the_first_frame_without_a_resend and test_sat_ch0_holds_against_a_thermostat_that_asks_for_heat. The written override is released and MsgID 16 of the thermostat reaches the boiler: test_a_tc_written_to_the_boiler_becomes_the_answer_to_msgid_9 and test_ac2_the_writes_of_msgid_1_16_and_24_reach_the_boiler_unchanged. All four are red on beta.813.

AC4 is met: ADR-360, Accepted by Robert on 2026-12-19 after two second readers (2026-12-18), before the code of 3d29236ce (2026-12-22). It amends ADR-223 and ADR-241 and touches ADR-066, and defines "served".

AC2 stays open: after the switch the answer on MsgID 9 is tested, but no test shows that Follow adopts a dialled setpoint after the switch. AC5 waits for that. AC6 stays open: the review in the notes was before the changes of 2026-12-22 and does not name them.

2026-12-25, for #6: the review of 3d29236ce was done today by reading the code (OTGW-field-data/_comms/task-3571-20261225/review-3d29236ce.md). It has seven findings; the split between a served thermostat and no thermostat holds. Robert, interactive in the coordinator session, 2026-12-25, asked at 14:55 and answered by 15:17, exact minute not recorded: "Alles repareren". Six findings are repaired in TASK-3860 before RC3; #6 stays open until then. Finding 1 (Push setpoint off while SAT runs) is a question for Sergeant D.

2026-12-26, otgw-dev, criterion 2, test only: tests/test_otd_follow_after_switch_3571.py, 12 tests. It runs the real code of the detection, the switch of ADR-376, the relay, the frame decoder and the Follow functions of SAT. After the switch, without a new command: the gateway sends no frames of its own, Push setpoint shows the setpoint of SAT on the thermostat, and Follow thermostat setpoint adopts a dialled setpoint without a TC= going back. All 12 are green on beta.934 (888ed6024). On the code of beta.813, before the switch, only the first part is red (it stays in master mode and sends 160 or 161 frames of its own); Push and Follow are green there too, in master mode. So the criterion as written, red on the code before it, holds for the switch itself and not for Push and Follow. The text of the criterion is a question to Robert; no tick in this note. Four wrong variants are each seen by the test; on beta.813 those four are skipped. Not covered: real bus timing, a real thermostat or boiler, the PIC path.

#2 has a new text, by otgw-dev. Robert, interactive in the coordinator session, 2026-12-26, about 08:13, passed on by the coordinator: "3571 #2", as proposed. Old text: "After the switch of ADR-376 (a thermostat appears while master mode runs) Push setpoint shows the SAT setpoint on the thermostat and Follow thermostat setpoint adopts a dialled setpoint, both without a new command from SAT or the user. Host test on the real code of TASK-1728, red on the code before it."

2026-12-26 otgw-docs, #2, evidence opened and read: tests/test_otd_follow_after_switch_3571.py, 12 tests green on beta.934; on the code of beta.813 3 red, all in the first part, and 4 skipped (the wrong variants). Evidence: OTGW-field-data/_comms/rc3-net-20261225/results/on-dev-934/, the two files with 3571 and old3571 in the name. Not covered: a real thermostat or boiler, real bus timing and the PIC path.
<!-- SECTION:NOTES:END -->
