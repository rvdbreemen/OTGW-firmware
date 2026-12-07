---
id: TASK-3152
title: >-
  SAT: a fresh 0.0 return temperature (MsgID 28 FreshZero) counts as missing
  return, so the flow-based start-up hold applies (Alexwijn/SAT#216 analogue)
status: Done
assignee: []
created_date: '2026-11-28T10:17:00Z'
updated_date: '2026-12-07T07:20:33Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1197000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D asked us to pay attention to https://github.com/Alexwijn/SAT/issues/216 (register entry 529, #dev-sat-mqtt message 1576179347008524500). Evidence from poc-dev at 313c4ba (not re-checked by otgw-docs): satPwmFlameOffHold SATcontrol.ino:1249-1251; satFeedClassIsFresh counts FreshZero as fresh (SATboilerFeed.h:113, :119-122); satReturnFresh :3043; satGetReturnTemp :3085; satNoReturnTemp :3108-3112; guard in satApplyPWM :1698 and the continuous start :2511 (returns the previous CS, the burner is not blocked). Fix idea: treat FreshZero as a missing return temperature when MsgID 28 never gave a non-zero value, so satNoReturnTemp() holds and the flow-based hold applies; also check the delta flow-return statistics. After the SAT mode-switching beta, not in the current build. Our pin 7beaaf5 is thermo-nova 5.0.0; the issue is on a later upstream line. Ground-truth rule: a second reader must open the same lines before any claim to Sergeant D or on GitHub.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host test on satNoReturnTemp with a fresh 0.0 return (MsgID 28 FreshZero) fails on 313c4ba and passes after the fix
- [x] #2 The flow-despite-zero-return statistics (delta flow-return) are checked and the result is written in the task notes
- [x] #3 Bench check on a boiler that reports 0.0 as return temperature, if one exists; otherwise stated as not verified
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Register entry 532 (Sergeant D, 2026-11-28 10:21 UTC, Q-216a answered A; his msgID18 in entry 531 was MsgID 28): a return temperature of exactly 0.0 is treated as missing, so the flow-based hold applies. Release 2.0.0, after the SAT beta, host test first (red on 313c4ba, then green). The place of the change (feed class FreshZero in SATboilerFeed.h or satReturnFresh in SATcontrol.ino) is for the builder; also check the delta flow-return statistics.

2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Fix at origin/dev:src/OTGW-firmware/SATcontrol.ino:3150 "if (satReturnFeedClass() == SatFeedClass::FreshZero && !picBoardTretValid()) return true;" inside satNoReturnTemp(). Test origin/dev:tests/test_sat_flow_return_validity.py:226 test_return_fresh_zero_counts_as_no_return_temperature_unless_the_board_sensor_reads; the harness compiles the real SATcontrol.ino block through satNoReturnTemp() (file docstring lines 8-16, compile_cpp import line 32, SAT_INO line 35) and supports OTGW_SAT_INO for old-vs-fix runs. Recorded run, commit e7c52ab0a (on origin/dev, tag v2.0.0-beta.503 per Final Summary) message verbatim: "Test (tests/test_sat_flow_return_validity.py): test_return_fresh_zero_counts_as_no_return_temperature_unless_the_board_sensor_reads is red on 313c4ba (nr=0 for the 0.0 reply) and green here; the whole file: 23 passed." || AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for: a delta flow-return statistics result in TASK-3152 notes (only the entry 532 note at lines 33-35, no statistics), in the fix commit e7c52ab0a message (none), via git log origin/dev --grep "delta flow" / "flow-return stat" (no hits), and in sibling TASK-3157 (no statistics). Not found. Risk that stays: A boiler that reports a real but intermittent 0.0 return while flow is present (or a 0.0 that is a sensor fault on some boilers and a real value on none) was never quantified from field data; the flow-based hold could trigger on units where the return is only briefly 0.0, changing the flame-off hold and start-up setpoint behaviour without anyone having checked how often that happens. Proposed follow-up: none || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for: a bench or ledger line for TASK-3152 or FreshZero in OTGW-field-data/_builds (*.md) and field-data markdown (grep found no TASK-3152 or FreshZero hit in any ledger), and a "not verified" statement in the task notes (Final Summary only says unticked ACs were not re-run). Neither a bench result nor the required explicit not-verified statement is recorded. Risk that stays: The FreshZero path is only proven in the host harness with stubbed clock, board sensor and Unknown-DataID bitmap; on a real boiler that answers MsgID 28 with 0.0 the interaction with the PIC board return sensor (picBoardTretValid) and the 5-minute post-boot wait (entry 263) is unverified on hardware. Proposed follow-up: none

2026-12-07 otgw-poc-dev, AC2 (analysis only, no SAT behaviour change). Source: every otframes.log under OTGW-field-data (347 hourly and unpacked files in 7 capture sets, 4.70 million frames, duplicates of the same file dropped per set) plus the decoded frames of 2 remote-telemetry units; boiler (B) answers to MsgID 28 only. Counts: 50434 READ-ACK answers in 5 sets, 0 of them exactly 0.0; 31 UNKNOWN-DATAID answers in 2 sets (the boiler does not know MsgID 28); 2 telemetry units: 2354 READ-ACK, 0 exactly 0.0. So a fresh 0.0 return occurs 0 times in 52788 answers. Delta flow-return (MsgID 25 minus MsgID 28, return > 0, flow >= 30 C, flame on, last flow <= 30 s old): n=13515, p1 5.4 K, p5 8.2, p50 11.3, p95 14.5, p99 28.7, min 0.3, max 37.5 (per set p50 8.0 to 11.6). Telemetry units (flow >= 30 C, no flame filter): n=1230, p1 0.0, p50 9.0, p99 16.0, min -3.0, max 25.0. Reading: with a real return the delta is 8 to 15 K in 90 percent of samples; a 0.0 return with flow >= 30 C would give a delta equal to the flow (>= 30 K), above the p99 of every set. That supports treating an exact 0.0 as missing (SATcontrol.ino:3150) but it is no proof, because no boiler in this data reports 0.0. AC3 (bench on a boiler that reports 0.0): not verifiable with this data and no such boiler is known to us; stated as NOT VERIFIED. Real TLS/boiler behaviour of a 0.0 reporter was not observed. Script and run: scratchpad flowret_stats.py (python -I, read-only), run 2026-12-07 08:3x.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: e7c52ab0a on origin/dev, tag v2.0.0-beta.503; ADR-307 decision 5 Commits: e7c52ab0a. Earliest beta tag: v2.0.0-beta.503. Reason: FreshZero return counts as missing: implemented, tested, shipped. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
