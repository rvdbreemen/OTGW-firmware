---
id: TASK-1654
title: 'Bench: second OTGW32 as an OpenTherm boiler simulator for SAT wire-level tests'
status: Done
assignee:
  - '@claude'
created_date: '2026-11-05T07:00:00Z'
updated_date: '2026-12-17T08:45:04Z'
labels:
  - sat
  - bench
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 778000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-05 (TASK-1412.20 R-1): a second OTGW32 runs the vendored OpenTherm library in slave mode as a programmable boiler, wired to the bench unit's boiler side, so ID25/ID28 Data-Invalid, Unknown-DataID, no-answer, ignition delays and DHW can be driven on the wire (replay cannot reach the flow/return feeds).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Simulator firmware or sketch answers MsgID 0/1/3/17/25/28 with scripted values and faults, driven by a scenario file
- [ ] #2 Bench unit sees the simulator as a boiler on the wire (B frames from the bus, not replay), shown in a capture
- [ ] #3 TASK-1412.20 SB05-SB09 and SB11 run on the wire with the expected SAT reactions recorded
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-05 (6c, worktree wt-6c-1654 on origin/dev c0d471ebf): AC1 host side built under tools/bench/ot-boiler-sim/ (separate PlatformIO project, no src/ change). Engine src/boiler_sim.cpp is pure C++ and reacts to the master: ID0 echoes master flags; CH active follows CH enable; flame needs heat demand (CH + written TSet >= demand_min 20 C) and lights ignition_delay s later, because SAT's PWM OFF keeps CH=1 and sends CS=10 (SATcontrol.ino:1601). Per-ID Data-Invalid/Unknown/no-answer, silence, fault, DHW draw come from .scn files; export_scenarios.py writes SB05-SB09 and SB11 from scripts/sat_bench_scenarios_1412_20.py (generator unchanged, 1412.20-v1, sha256 per file in data/index.txt); SB11 wire variant ignition_delay=120. Other IDs the bench unit polls (OTDirect.ino otSchedule[]) are answered, so no unscripted Unknown-DataID confounds a run. Evidence: python test/host/test_ot_boiler_sim.py -> 17/17 PASS (MSVC; frames encoded by the generator's frame()); mutants red: Data-Invalid ignored, ID0 HB not echoed, ignition delay ignored, no-answer ignored, demand ignored. EOL bug found and fixed (.gitattributes eol=lf; --check stale -> up to date). evaluate.py --quick 83 passed / 0 failed. NOT verified: src/main.cpp sketch not compiled (pio run would bypass the build lock, TASK-1488; question to 6b), nothing ran on a board; AC1 left unchecked. Classic PIC: whether it originates requests without a thermostat is not checked. Commits 6b6f163bc, 19fae5d2a, 133b8072b (local, handed to 6b).

Full sweep scripts/run_tests.py in wt-6c-1654: 153 passed / 7 failed. Fixed: tests/test_sat_kd_warmup_sim_1655.py (TASK-1656 moved the port to 0.063; commit 09d9ce606). Also failing on clean c0d471ebf: test_boiler_unsupported_origin, test_local_frame_consumers, test_ot_support_migration. Not re-run clean: test_capture_tool, test_refresh_storm, test_sat_lowload_contract (diff adds files only). test/host/test_ot_boiler_sim.py PASS in the sweep. Asked 6b about compiling via pio run (build lock).

2026-11-05: pushed to origin/dev e5578aa52..29fbac698 (6b's go), 4 commits rebased (simulator, EOL attributes, heat-demand flame, TASK-1655 baseline fix). Push gate slip: my chained command piped the host test into tail, so a FAIL (committed_scn_files_match_export) did not stop the push. Cause checked: working copy only. git ls-files --eol shows i/lf w/crlf attr eol=lf; the rebase replayed commit 1 before .gitattributes existed. After deleting and re-checking out data/: --check 'up to date', test/host/test_ot_boiler_sim.py exit 0. The pushed blobs are correct. AC1 firmware-compile half stays open: compiling tools/bench/ot-boiler-sim needs a lock-aware build.py hook for tools/bench or Robert's OK (6b raises it with Robert; 6b declined a direct pio run, TASK-1488). AC2/AC3 need a second OTGW32, which does not exist yet.

Robert 2026-11-05 (session): parked to 2.1.0: the wire-level bench (second OTGW32 as boiler simulator) is not a 2.0.0 condition; replay plus field validation suffice for now. Delivered so far stays (1412.20 AC3 procedure + fixtures; 1654 host-side simulator code).

2026-11-05 ~18:30 6c: AC1 compile half done, with Robert's one-time OK for a direct pio run of tools/bench/ot-boiler-sim. The lock was kept: the wrapper took build.py acquire_build_lock() first, waited for the wt-1451 build, then checked commit charge (81.0% < 85%). Built with pio run -j 4, PLATFORMIO_CORE_DIR D:/DevData/platformio, worktree wt-6c-1654 at 29fbac698. Result: [SUCCESS] Took 117.17 s, exit 0. RAM 10.3% (33744 / 327680 B), Flash 29.1% (381715 / 1310720 B). One warning, in the vendored library and not in our code: OpenTherm.cpp:174 -Wvolatile. Lock released, worktree clean. Not verified: the answers on the wire; that is AC2. Classic+S3 as the sim board was researched and rejected: the ESP has only the PIC UART (boards.h:165-171, HAS_DIRECT_OT 0), gateway PIC firmware can only override responses per ID (SR=), and interface.hex would need a PIC flash, which is forbidden. AC2/AC3 need a second OTGW32. Status and milestone stay To Do / 2.1.0, as Robert set them (via 6b).

2026-12-11 otgw-docs, on the coordinator's order, no status change. What changed since the parking of 2026-11-05 ('replay plus field validation suffice for now'): TASK-3036 AC2 (bench of the flow hand-back and its resume) needs the flow feed (MsgID 25) on the bench, and a replayed line never reaches it. Source, read by me at origin/dev 810fcd417: docs/sat/bench-simulator-1412-20.md section 2, table row 'Flow MsgID 25 and return MsgID 28 feeds: No' (satFeedEventForFrame() in SATboilerFeed.h returns None for a replayed frame; test tests/test_sat_flow_return_validity.py test_only_a_boiler_reply_refreshes_the_flow), and the SAT simulation returns the feed class Valid always, for the flow at SATcontrol.ino:3111 (satFlowFeedClass) and for the return at :3118 (satReturnFeedClass). Honest nuance: the limit itself was already known on 2026-11-05, the description of this task says 'replay cannot reach the flow/return feeds'. What is new is that an acceptance criterion of a 2.0.0 task (TASK-3036 AC2) now depends on exactly that feed, so the premise that replay is enough for 2.0.0 no longer holds for that case. This task still needs a second board and wiring from Robert (AC2 and AC3 open); the options for TASK-3036 AC2 are put to Robert as one DM.

2026-12-11 otgw-docs, on the coordinator's order, no status change: TASK-1654 stays To Do and is not built. Robert answered B in DM 1580906614490136617 on the evidence question of TASK-3036 AC2, so option A of that question (build a second OTGW32 as boiler simulator for this) was not chosen. The coordinator relays that Robert said afterwards in chat that we do not build our own boiler simulator; relayed, his words not seen by otgw-docs, to be quoted verbatim when supplied. The field check of the three flow hand-back parts moved to TASK-3409 (milestone 2.1.0, needs-hardware). Nothing in this task is ticked or changed; milestone stays 2.1.0.

2026-12-11 otgw-docs, on the coordinator's order, no status change. Robert, interactive 12:19, typed in the coordinator chat, exact words as relayed by the coordinator, typos as typed: "Doe mij eens een inschattingwe gaan taak 1654 een eigen ketelesimulator bouwen niet doen." Reading (ours, not his words): TASK-1654, building our own boiler simulator, is not done; the first words ask the coordinator for an estimate whose subject is not in this line. This replaces the earlier relayed note, whose words were not seen. Task stays To Do, milestone 2.1.0, nothing ticked.

2026-12-17 09:43: Robert's order, interactive 09:42 (CLI), relayed by the coordinator, verbatim: "Ik ben wel klaar met epic 1412 en taken die daaraan gerelateerd zijn. Low Load functi ehebben we voldoende bewezen intussen." The coordinator extended it to this task (built for TASK-1412.20, milestone 2.1.0).

Waiver AC2 (Robert, interactive 09:42): "Ik ben wel klaar met epic 1412 en taken die daaraan gerelateerd zijn. Low Load functi ehebben we voldoende bewezen intussen." for "Bench unit sees the simulator as a boiler on the wire (B frames from the bus, not replay), shown in a capture"

Waiver AC3 (Robert, interactive 09:42): "Ik ben wel klaar met epic 1412 en taken die daaraan gerelateerd zijn. Low Load functi ehebben we voldoende bewezen intussen." for "TASK-1412.20 SB05-SB09 and SB11 run on the wire with the expected SAT reactions recorded"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
TASK-1654 closed on Robert's order (interactive 09:42), not on its own evidence: 2 open acceptance criteria are waived. Kept: the host side under tools/bench/ot-boiler-sim/ (separate PlatformIO project, no src/ change) stays in the repo and is reusable; nothing is deleted. NOT proven: no wire-level run with a second OTGW32 as boiler, no SB05-SB09 and SB11 results on a real bench. Risk that stays: the SAT wire-level reactions to Data-Invalid, Unknown-DataID and no-answer are covered by host tests only; no energy or heat-pump suitability claim may be published. Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
