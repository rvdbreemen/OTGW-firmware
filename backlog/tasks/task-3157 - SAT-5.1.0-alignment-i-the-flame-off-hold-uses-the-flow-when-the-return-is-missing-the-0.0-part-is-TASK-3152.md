---
id: TASK-3157
title: >-
  SAT 5.1.0 alignment: i, the flame-off hold uses the flow when the return is
  missing (the 0.0 part is TASK-3152)
status: Done
assignee: []
created_date: '2026-11-28T17:44:00Z'
updated_date: '2026-12-06T23:35:18Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1202000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decision: ADOPT 5.1.0 partly. Adopt register entry 532 (a return of exactly 0.0 counts as missing, so the flow-based hold applies): that part is TASK-3152, link and do not duplicate. KEEP our wait of 5 minutes after boot with the previous setpoint until the return is known (entry 263): until the first return answer flow + 18 is a guess, the previous setpoint is not (poc-dev, safety argument about our code path). Source 5.1.0: heating_control.py:605-613. Our code: SATcontrol.ino satApplyPWM guard and satContinuousSetpoint. Conflicting or related entries: 263, 135, 149, 151, 532. Risk low: only boilers without a return. Part of the SAT 5.1.0 alignment (Robert, coordinator chat 2026-11-28 16:11, register entry 542: align to 5.1.0, ours only where better; the team decides each point). Decision table: OTGW-field-data/_comms/sat_5_1_0_decision_table_2026-11-28.md (architect, revised 16:3x after poc-dev), record ADR-307 (Proposed). 5.1.0 = Alexwijn/SAT tag 5.1.0, commit 9c2fad9, citations custom_components/sat/<file>:<line>; delta docs/sat/alex-sat-5.1.0-delta.md. Rank (ADR-292): our implementation and Sergeant D's recorded decisions first; a conflicting entry is named and Sergeant D is informed afterwards, not asked. The first beta (build 313c4ba) is unchanged by this task. Step 1 order: a then h (a pair), then d1, k, i.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 TASK-3152 carries the 0.0 part; this task states in its notes what else (if anything) differs from 5.1.0 after the 5 minute wait is kept
- [x] #2 Host test red on the code before the change, green after (test name in the notes)
- [ ] #3 Bench by otgw-bench-tester in an approved SAT simulation window, result in the notes; BlueFlame informs Sergeant D afterwards
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): 0.0 part carried by TASK-3152: commit e7c52ab0a (on origin/dev, git merge-base --is-ancestor confirmed) 'chore(meta): SAT point i, a return of exactly 0.0 counts as missing (entry 532 ...)', code at origin/dev src/OTGW-firmware/SATcontrol.ino:3150 'if (satReturnFeedClass() == SatFeedClass::FreshZero && !picBoardTretValid()) return true;'. The remaining difference is stated in docs/adr/ADR-307-...md:116 at origin/dev: '6. (i, rest) The 5 min wait after boot keeps the previous setpoint until the boiler is confirmed to have no return (entry 263). 5.1.0 uses the flow at once (heating_control.py:605-613).' and in the e7c52ab0a body: 'Alexwijn/SAT 5.1.0 uses the flow at once when the return is missing, ours waits because until the first MsgID 28 answer the flow + 18 would be a guess'. The task Final Summary points to ADR-307 decision 6. Caveat: TASK-3157 has no Implementation Notes section; the statement lives in ADR-307 and the commit, not in the task notes. || AC2 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Commit e7c52ab0a message (recorded run result, verbatim): 'Test (tests/test_sat_flow_return_validity.py): test_return_fresh_zero_counts_as_no_return_temperature_unless_the_board_sensor_reads is red on 313c4ba (nr=0 for the 0.0 reply) and green here; the whole file: 23 passed.' Test present at origin/dev tests/test_sat_flow_return_validity.py:226. The kept 5 min wait is exercised by test_return_absent_for_5_minutes_counts_as_no_return_temperature (same file, line after :229). Not re-run in this triage; test name is in the commit, not in task notes. || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for a bench result in OTGW-field-data (_builds ledgers, _comms) and task notes: none. The bench plan OTGW-field-data/_comms/bench_plan_5_1_0_step1_2026-11-28.md:14 says point i is 'not benchable here ... NO: the code returns early under simulation, and replayed 28 frames never reach SAT. Needs a real boiler/slave or the wire emulator ... Say host test only in the report, do not claim a bench PASS.' and :40 'i: host test only (test_sat_flow_return_validity.py, red on 313c4ba, green on 38b8b86eb). No bench claim.' Also confirmed in code: satNoReturnTemp() returns false under settings.sat.bSimulation (SATcontrol.ino at origin/dev, line before :3150). No record found of BlueFlame informin Risk that stays: The FreshZero path and the kept 5 min wait were never exercised on a real boiler or wire emulator: a boiler that answers MsgID 28 with 0.0 could still keep the previous CS or misbehave in the flame-off hold, only host tested. Sergeant D may not have been told what shipped for point i. Proposed follow-up: none
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: ADR-307 decision 6 (opened) keeps the 5 min wait; 0.0 part in e7c52ab0a, beta.503 Commits: e7c52ab0a. Earliest beta tag: v2.0.0-beta.503. Reason: Deliverable was to adopt the 0.0 part (3152) and keep the 5 min wait; ADR-307 decision 6 records exactly that. No code left. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
