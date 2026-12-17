---
id: TASK-1412
title: >-
  SAT low-load remediation epic: ordered implementation, bench acceptance and
  field proof
status: Done
assignee:
  - '@claude'
created_date: '2026-10-27T23:40:00Z'
updated_date: '2026-12-17T08:44:50Z'
labels:
  - epic
  - sat
  - low-load
  - beta.1
milestone: 2.1.0
dependencies:
  - TASK-1412.26
documentation:
  - docs/sat/sat-low-load-remediation-plan-2026-10-28.md
  - docs/sat/sat-low-load-verification-plan-2026-10-28.md
  - docs/sat/sat-low-load-execution-backlog-2026-10-28.md
  - docs/sat/sat-low-load-execution-backlog-2026-10-28.json
  - docs/sat/evidence/2026-10-28-low-load-backlog-order.json
  - docs/sat/sat-low-load-agent-handoff-2026-10-28.md
priority: high
type: feature
ordinal: 550000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Execute the TASK-1411 review programme for R01-R42 using the existing implementation tasks plus bounded missing work. Preserve recorded designer decisions and required approvals. Deliver corrected control, reliable evidence and named equipment/transport validation. Mandatory sequence: contracts and red tests -> scoped fixes -> host integration -> closed-loop simulation -> real-board bench simulation with emulated plant -> bench acceptance -> controlled equipment commissioning -> tester field validation -> independent release evidence. Field validation cannot start before bench acceptance. New work is appended after the existing queue; dependencies, not IDs, determine readiness. This epic does not authorize a controller replacement or contacting testers.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Every issue R01-R42 has an execution owner task and an objective verification gate, with existing fix tasks reused.
- [ ] #2 The task dependency graph is acyclic, preserves existing prerequisites and blocks tester field validation until bench acceptance and equipment preflight pass.
- [ ] #3 LL-001..004 and LL-010..023 have reproducible results tied to the tested revision; expected failures, missing checks and unavailable infrastructure cannot pass release acceptance.
- [ ] #4 PH-PIC, PH-OTD, PH-PROFILE and PH-FIELD are passed for each claimed supported combination or that combination is explicitly excluded from the release.
- [ ] #5 An independent final evidence review verifies the implementation, physical results, rollback and limitations; no unmeasured energy or heat-pump suitability claim remains.
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
2026-10-28 Robert requested graph update and builder communication: preserve the already committed reconciliation; link TASK-1422/1424 into post-DHW verification and TASK-1413 into model-baseline verification; serialize pending SATpid.ino writers after 1368/1270 without putting Q53 or persistence-cadence decisions in front of independent fixes; refresh execution markdown/JSON and graph audit from actual task metadata; publish handoff on active tasks 1368/1409 and the epic; verify acyclicity and mandatory bench-to-field gates; commit only these task/document changes. No firmware implementation or status completion in this update.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Created 26 child tasks after the pre-existing maximum ordinal 549000; epic 550000 and children 551000..576000. Existing SAT fix tasks retain their original position/status and gain explicit prerequisites. The parent depends on final independent evidence acceptance; no child depends on the parent. Bench acceptance TASK-1412.22 blocks controlled equipment TASK-1412.23, tester readiness TASK-1412.24 and tester field runs TASK-1412.25. No firmware implementation, bench execution or tester contact has occurred in this planning update.

Sequencing audit passed: 47 graph nodes, zero dependency cycles, all 42 review issues assigned to non-final execution owners, all 26 new children after the previous queue maximum, and every equipment/tester/final path includes TASK-1412.22 bench acceptance. Actual task metadata matches the execution manifest. This audits scheduling only; all children remain To Do and no implementation/physical pass is claimed. evaluate.py --quick: 78 passed, 0 failed, 0 warnings, 7 info.

## Re-sequencing 2026-10-28 (after Sergeant D answered Q15-Q51)

Sergeant D's answers (entries 67-94) removed most of the approval blockers, and gruijter's alpha.514 capture
(entry 92) shows the defect testers feel today: after hot water the PWM OFF wait restarts on every hot-water
flame-off (~23.5 min CH delay), and an ON phase that starts flame-off ends after one tick. The dependency graph
stays; the order inside it changes so that this defect is fixed first, with old-vs-fix proof.

- TASK-1412.2 is split. A thin PWM-anchor contract (entries 43, 80, 89-91, 92) is written first and unblocks a
  PWM slice of TASK-1412.3. The full OT low-load crosswalk (low-load permission, measurement validity) runs in
  parallel and does not gate the PWM slice.
- Wave 1 (critical path): TASK-1412.1 (records, mostly done 2026-10-28) -> PWM contract slice -> TASK-1412.3
  PWM slice (real-code harness as tests/test_sat_hp_pwm.py; replay of the 2026-10-27 hot-water draws and the
  slow-ignition case, red on HEAD) -> TASK-1382 + TASK-1380 (one candidate) -> TASK-1383 -> TASK-1407
  (pwm_on/pwm_off in the SAT log, so the fix is visible) -> bench old vs fix on the Classic.
- Wave 2: TASK-1421 (count at the ON start, never a hot-water flame; hard dependency on TASK-1382) ->
  TASK-1419 (heat pumps) -> TASK-1420 (sustained switches).
- Wave 3: TASK-1368 -> TASK-1270 -> TASK-1381, then the PID parity tasks one at a time (they share SATpid.ino):
  TASK-1416, TASK-1417, TASK-1418, TASK-1414, TASK-1415 (write cadence is Robert's call).
- Wave 4: TASK-1413 (auto-tune removal; API removal recorded in ADR-198, Proposed), TASK-1409, TASK-1412.4/.5/.6,
  TASK-1365 close-out.
- Blocked on Sergeant D: TASK-1373 (Q15b, Q41), TASK-1375 (Q16), TASK-1355/ADR-199 (Q20b), Q28 rounding.
- Validation sequence TASK-1412.18 -> .26 is unchanged.

2026-10-28 maintainer decision (Robert, in session): alphas keep reaching testers after a bench old-vs-fix proof per fix; TASK-1412.22 gates only the formal field-validated claim and the release, not alpha builds.

2026-10-28 dependency reconciliation (Robert's go: reconcile the graph alongside the wave-3 work; scout+verifier report): removed TASK-1412.3 from TASK-1420 (Done), 1368, 1270, 1381, 1413, 1409; replaced it by TASK-1368/1270 on 1417/1414. Reason (precedent TASK-1419): these tasks carry their own red/green host tests and recorded decisions; TASK-1412.3 absorbs them into LL-003/LL-004/LL-020 later. Kept on 1412.4-.6 (LL-010/011/017 PENDING and contracts missing). Added 1428/1429 to 1412.8, 1423 to 1412.10, 1425 to 1412.15, 1426 to 1412.18, 1412.5 to 1428. Not changed: Done tasks 1380/1382/1383/1407 still list 1412.3 (history). docs/sat/sat-low-load-execution-backlog-2026-10-28.md and the backlog-order JSON are now stale on these edges. Real blockers outside the graph: TASK-1381 AC#2 (Sergeant D OK, Q53 queued), TASK-1426 (entry 21, Q54 queued), TASK-1415 AC#3 (Robert: write cadence, entry 74).

2026-10-28 Codex execution-graph update completed at Robert's request: preserved reconciliation 6dda1e15a, linked 1422/1424 into 1412.7 and 1413 into 1412.16, encoded the serial PID writer chain without Q53 blocking independent fixes, refreshed markdown/JSON and audit. Audit: 63 nodes, zero cycles, 42 issue owners, all relevant SAT follow-ups in the epic closure, bench required for formal field stages; injected cycle and bench-bypass controls rejected. Builder handoff published in comments on 1368/1409/1270 and this epic, linked from AGENTS.md and CLAUDE.md. No direct active builder endpoint was available and no acknowledgement is claimed. Active builders retain ownership of 1368/1409 and all firmware edits. No control change or task completion claimed.

Robert 2026-10-30 (session, coordinator otgw-firmware-b8): WAIVER of the field-validation order for the first 2.0.0 beta (target Sun 2026-11-01). SAT ships experimental / opt-in (default off); SAT field data may come from named testers who enable it knowingly, before 1412.21/.22 bench and equipment acceptance. The epic stays the route to 'SAT stable'; this waiver covers field-data collection only, not a stable claim.

2026-11-04 Robert (interactive): the official 2.0.0 stable release waits until SAT low-load is field-validated (epic TASK-1412 closed: 1412.16-26), not 'SAT experimental'. Estimate 4-6+ weeks, gated by testers and heating-season data.

2026-11-16 PROPOSAL (comms 92, for the coordinator's decision after 20:00; not decided): how this epic relates to the 2.0.0 stable gate. Facts: the epic was written for the 4 Nov gate (bench simulator, then controlled equipment, then tester field); TASK-1740 (Robert 2026-11-08) replaced that gate for 2.0.0 stable with SAT still experimental, entry 386 makes 'today's answers implemented' the SAT criterion, and Robert set 21 Nov provided the Wed-Fri field runs are clean (DM 1571882395228184719). Children .20-.23 (real-board bench simulator, equipment commissioning) are already milestone 2.1.0; .24, .25, .26 are 2.0.0 and To Do (3, 3 and 4 open ACs); the epic ACs are 0/5.

Option A (recommended): the epic and its full gate move to 2.1.0, and 2.0.0 takes a reduced slice. In 2.0.0: .24 (field protocol) = the field-run request for the Wed-Fri runs; .25 (field validation) = those runs, evidence per tester (indigo_light Vitodens beta.350 long-run first); epic AC3 is met only for the host LL contract (all ids green per TASK-1888), the bench and field LL rows stay 2.1.0. To 2.1.0: epic AC1 (R01-R42 owner bookkeeping), AC2 (equipment preflight before field), AC4 (PH-PIC/PH-OTD/PH-PROFILE/PH-FIELD per combination), AC5 and .26 (independent evidence review); the 2.0.0 notes keep 'SAT experimental' and make no energy or heat-pump suitability claim, which is AC5's intent. Consequence: the 2.0.0 gate stays TASK-1740 alone and nothing here can block 21 Nov by bookkeeping. Option B: keep the epic at 2.0.0 and have Robert waive ACs 1, 2, 4, 5 and .26 one by one; same outcome, five extra decisions for him. Main risk of A: the bench-simulator and equipment steps slip past 2.0.0 for good; mitigation: .20-.23 already carry 2.1.0.

Conflict to record either way: TASK-1412.4 (Done) 'Honor slave low-load permission across SAT entry and active PWM' is reversed by Sergeant D entries 392 and 393 (MsgID 3 HB bit 4 no longer gates PWM; TASK-2000, beta.350, ADR-251 Accepted). Its R-issue in docs/sat/sat-low-load-remediation-plan-2026-10-28.md should be marked superseded by entries 392/393, not reopened.

2026-11-16 DECIDED by Robert (DM 1571910380756668488, relayed by the coordinator): option A of the proposal above. The epic and its full low-load gate move to milestone 2.1.0. 2.0.0 keeps the reduced slice: TASK-1412.24 = the field-run request, TASK-1412.25 = the Wed-Fri runs (indigo_light's beta.350/351 long-run first), epic AC3 only for the host LL contract. The 2.0.0 stable gate is TASK-1740. This supersedes Robert's 2026-11-04 directive '2.0.0 stable waits until SAT low-load is field-validated (epic closed: 1412.16-26)'; recorded in docs/process/directive-changelog.md. TASK-1412.26 (independent evidence review) moves to 2.1.0 with the epic; the R-issue of TASK-1412.4 is marked superseded by 95 (TASK-2000 owner).

2026-11-18 field data point (n=1 per arm, NOT proof yet; comms 92): gruijter, OTGW Classic + S3, Intergas boiler (no MsgID 14/15/28 support), Honeywell Round Connected, beta.356. SAT ON 17 Nov vs SAT OFF (Honeywell) 18 Nov, same clock window. Captures: #alpha-testing 1572708913441276034 (ON) and 1572709052100640932 (OFF); analysis posted 1572721027119841491 / 1572721048552476685 / 1572721058363220090; gas meter CSV 1572738176320016404; result 1572739227655868458. Comfort equal (setpoint >=19 C, 8.9 h each: MAE 0.17 vs 0.18 C, within +/-0.3 C 82 vs 84 %). CH starts per 100 heating degree-hours 11.5 vs 27.8 (0 vs 16 runs < 3 min). Modulation during CH flame mean 10.4 vs 25.7 %. Return during CH flame 31.6 vs 31.1 C (no difference). Gas MEASURED (meter, local 01:00-17:00): 3.029 vs 2.373 m3 = raw +28 % on the colder day (outside mean 5.1 vs 9.8 C, 192.1 vs 122.3 heating degree-hours base 18 C); per 100 degree-hours 1.58 vs 1.94 m3 = SAT about -19 %. Caveats: meter includes hot water (0.50 vs 0.42 h DHW burns), degree-hours ignore sun/wind/gains, the 17 Nov schedule had an extra 18.0 C step at 06:46, one day each. More ON/OFF meter days requested. Work files: comms scratchpad gr1118/work (compare.json, comparison.png).

2026-12-02 (otgw-docs, relayed by the coordinator: Robert, CLI, 2026-12-02 06:28-06:31): the epic is on milestone 2.1.0 by Robert's decision of 2026-11-16 (DM 1571910380756668488, relayed by the coordinator; see the DECIDED note above). TASK-1412.4 (Done, 'Honor slave low-load permission across SAT entry and active PWM') is reversed by Sergeant D's entries 392 and 393 (2026-11-16: MsgID 3 HB bit 4 no longer gates PWM) and by ADR-251 (Accepted, 'MsgID 3 plays no part in SAT PWM ... amends ADR-249'). Status of this task is left as it is and the child tasks are not touched.

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Epic with no code of its own (milestone 2.1.0, Robert DM 1571910380756668488); all 5 ACs open: R01-R42 execution owners and gates, LL-001..004 and LL-010..023 results, PH-PIC/OTD/PROFILE/FIELD physical evidence, independent final review. They need bench and field evidence on the exact candidate and wait on child tasks (TASK-1412.26 stays In Progress with otgw-poc-dev). Not Done: these are hard safety and regression claims, and no unmeasured energy or heat-pump claim may remain. SAT behaviour untouched by this audit.

Robert, interactive 09:34 (relayed by the coordinator), last clause of his sentence about TASK-1412.26: "... en epic 1412 blijft In Review, niet Done." Nothing else on this epic changes.

2026-12-17 09:41: Robert's order, interactive (CLI), relayed by the coordinator, verbatim: "Epic 1412 naar done." It overrides the earlier clause "epic 1412 blijft In Review, niet Done" of his 09:34 sentence about TASK-1412.26; he decides.

Waiver AC1 (Robert, interactive 09:41): "Epic 1412 naar done." for "Every issue R01-R42 has an execution owner task and an objective verification gate, with existing fix tasks reused."

Waiver AC2 (Robert, interactive 09:41): "Epic 1412 naar done." for "The task dependency graph is acyclic, preserves existing prerequisites and blocks tester field validation until bench acceptance and equipment preflight pass."

Waiver AC3 (Robert, interactive 09:41): "Epic 1412 naar done." for "LL-001..004 and LL-010..023 have reproducible results tied to the tested revision; expected failures, missing checks and unavailable infrastructure cannot pass release acceptance."

Waiver AC4 (Robert, interactive 09:41): "Epic 1412 naar done." for "PH-PIC, PH-OTD, PH-PROFILE and PH-FIELD are passed for each claimed supported combination or that combination is explicitly excluded from the release."

Waiver AC5 (Robert, interactive 09:41): "Epic 1412 naar done." for "An independent final evidence review verifies the implementation, physical results, rollback and limitations; no unmeasured energy or heat-pump suitability claim remains."
<!-- SECTION:NOTES:END -->

## Comments

<!-- COMMENTS:BEGIN -->
author: @codex
created: 2026-10-28T20:08:00Z

---

Robert requested this builder handoff from Codex. Read docs/sat/sat-low-load-execution-backlog-2026-10-28.md (current schedule) and docs/sat/sat-low-load-agent-handoff-2026-10-28.md before the next task. Keep current 1368 and 1409 work; this update changes only metadata/docs. Main PID chain: 1368 -> 1270 -> 1416 -> 1417 -> 1418 -> 1414 -> 1423 -> 1415. 1381 branches after 1270 and still waits on Q53; 1415 waits on Robert for write cadence. Q55 is answered by entry 111. 1409 is independent, followed by telemetry verification with 1425. Include 1422/1424 and 1413 in their integration gates. Do not resolve the ID6/MaxTSet contract or any open question by assumption. Per-fix bench old-vs-new proof is required before tester alphas; formal 1412.18 -> .26 validation remains required. Do not stage or overwrite another worker's source/task changes; coordinate shared SATpid.ino edits one at a time.

---

created: 2026-11-09T20:33:00Z

---

Field report gruijter 2026-11-09 20:27 UTC (msg 1569448447248048138): house cooled to 15 °C while away, slow remote warm-up (thermal mass); disturbances: living-room door open all day, bathroom radiator valve stuck open; graph PNG + CSV posted, no full capture; not analysed (capture rule); --long-run capture requested by 97. Waiting for capture.

---

created: 2026-11-09T20:37:00Z

---

Follow-up to the gruijter note: Robert had the graph CSV analysed anyway (an exception to the capture rule for this one). Analysis by otgw-firmware-97, posted with a chart (msg 1569450300778221699); CSV, not a capture; 2-min samples 06:26-21:21. Room stays 0.2-0.3 °C below each target (17.2 for 17.5, 18.3 for 18.5, 19.2 for 19.5). 37 burns, mostly 10-24 min, off 2-16 min (median 10), CS 10 between burns (PWM off, thermo-nova heating_control.py:388-390). Modulation 5-12 % average per burn, flow 40-47, return 30-38; the first burn reaches 100 %. Outside 2.4/9.9/2.3. DHW 3x. Data local in RvdB\capture-gruijter-1109 (user data, not committed).

---
<!-- COMMENTS:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed on Robert's order (interactive 09:41, "Epic 1412 naar done."), not on the epic's own acceptance evidence. The nine Done subtasks (TASK-1412.4, .5, .12, .15, .16, .18, .19 with their listed evidence, and TASK-1412.26 Done under his 09:34 sentence) and the R01-R42 crosswalk (docs/sat/sat-low-load-r01-r42-crosswalk-2026-12-07.md, 34 rows closed host-tested, implemented or excluded; 8 rows excluded from the release by Robert) prove: the SAT low-load rules are implemented and covered by host tests (test_sat_lowload_contract.py with its delegated modules and the per-row files named in the crosswalk). AC1..AC5 are all waived (waiver lines in the notes).

NOT proven: no physical LL or PH evidence (PH-PIC, PH-OTD, PH-PROFILE, PH-FIELD) on any supported combination; no matched A/B/B/A field measurement (R42); no independent final evidence review of implementation, physical results, rollback and limitations (AC5); no field validation; LL-016 host fixture skipped. I did not rerun any host test for this closure.

Risk that stays: any energy, comfort, compressor or heat-pump suitability claim for SAT low-load stays unmeasured and must not be published. Follow-up: the six To Do subtasks TASK-1412.20 to .25 stay To Do under milestone 2.1.0 (checked: all six carry milestone 2.1.0, nothing changed); they are not closed by this order.

Correction 2026-12-17: the Done subtasks of this epic are nine: TASK-1412.4, .5, .12, .15, .16, .18, .18.1, .19 and .26.
<!-- SECTION:FINAL_SUMMARY:END -->
