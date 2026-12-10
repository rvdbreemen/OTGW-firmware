---
id: TASK-3167
title: >-
  SAT: underfloor cold setpoint 21 to 22, a request of exactly 22 idles like
  5.1.0 (Sergeant D, Q-COLD21a = B)
status: Done
assignee:
  - '@claude'
created_date: '2026-11-28T21:25:00Z'
updated_date: '2026-12-10T21:43:17Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1207000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Sergeant D answered Q-COLD21a with B (#dev-sat-mqtt 1576346794294775885, 2026-11-28): for underfloor a request of exactly 22 idles like SAT 5.1.0 (heating only above 22). This modifies the underfloor part of entry 7 (21 becomes 22). Radiators were not asked: keep 28.2. No code before docs has recorded the new entry and the coordinator says go.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The underfloor cold setpoint is 22 (SAT_COLD_SETPOINT_FLOOR, SATcontrol.ino:136, satGetColdSetpoint :449-453); radiators stay 28.2; the rule stays 'at or below' (entry 98), so exactly 22 idles and CH is off, heating only above 22; 5.1.0 citation heating_control.py:90 and :310, const.py:41 (tag 9c2fad9a7)
- [x] #2 A host test is red on the old code (request 22 underfloor heats, CH=1) and green on the fix (idles, CH=0; 22.1 heats); radiator boundary tests unchanged and green
- [x] #3 The resume threshold after a cold cutoff is decided and recorded: entry 199 hysteresis 0.5 stays (resume above 22.5) unless Sergeant D says otherwise; tests/test_sat_zone_aggregation.py and every other test naming 21.0 updated
- [ ] #4 python evaluate.py --quick shows no new FAIL; full SAT sweep -j 1 green on the tip; ADR-199 amendment written as a PROPOSED ADR via adr-kit if the decision rule changes (never self-accepted)
- [x] #5 Bench through the bench-tester on an underfloor profile (REWRITTEN 2026-11-29 on Robert's decision A, DM 1576508911689666591): request 14.7 idles ('at or below the cold setpoint 22.0') and requests 22.9-26 pass through while satsimulation is TRUE (bench-tester EVIDENCE_beta504_b4467c7.md, 08:22:39-08:38:12, flag back FALSE); the exact border 22.0/22.1 and the hysteresis 22.2/22.5/22.6 are proven by the host test tests/test_sat_cold_setpoint_underfloor.py (real code, red on the 21.0 source, green on 22.0), NOT on a real boiler
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
PLAN (no code before docs records the new entry and the coordinator says go; beta.503 chain first). Change: SAT_COLD_SETPOINT_FLOOR 21.0 -> 22.0 (SATcontrol.ino:136) and its comment and the satGetColdSetpoint comment (:447-448); radiators 28.2 untouched. Rule stays 'at or below' (entry 98): request 22.0 idles, CH off; 22.1 heats; this equals 5.1.0 heating_control.py:90 (ON only when requested > COLD_SETPOINT 22) and :310 (CH on only when CS > 22), const.py:41. Hysteresis 0.5 (entry 199) is kept by our reading: resume above 22.5, not above 22 as in 5.1.0; this is a stated interpretation, to be recorded in the new entry and put to Sergeant D only if docs/coordinator say so. Files: SATcontrol.ino (constant and comments), tests/test_sat_zone_aggregation.py (COLD FLOOR 21.0 and the 27.0 arithmetic at :275-277) plus a new boundary test (22.0 idles, 22.1 heats, resume 22.5) red on old code; check tests naming underfloor cold in test_sat_ceiling_paths, test_sat_lowload_contract, test_sat_max_tset, test_sat_pwm_override, test_sat_published_curve; docs: firmware-sat-spec.md:462 and :514, ADR-199 amendment as a PROPOSED ADR via adr-kit if the decision rule changes (the constant 21 is in ADR-199: amend, never self-accept). Entries relied on: 7 (21 becomes 22 for underfloor, modified by the new entry), 98 (at or below stays), 199 (hysteresis 0.5), 557 (named by the coordinator; NOT present in the register pointer of this tree e698ecd, to be read when docs has it), new entry to follow via BlueFlame. Review: advisor and a second reader on the diff and on the 5.1.0 citations (opened from tag 9c2fad9a7 in this session: heating_control.py:90, :310, const.py:41-42 confirmed). Evidence plan: red/green host test, evaluate --quick, full SAT sweep -j 1, bench-tester on an underfloor profile (CH=0 at 22, CH=1 at 22.2). Risk: an underfloor house with a request between 21 and 22 stops heating where it heated before; that is the decision.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-28 22:3x coordinator approved the plan. Hysteresis (entry 199, 0.5 C, resume above 22.5 vs 5.1.0 above 22): OUR interpretation, queued, not asked (docs adds it to open-questions.md as queued). Entries for the citation (per coordinator, NOT yet verified in my tree, whose register pointer is e698ecd): 560 = Sergeant D's B answer (underfloor 22), 557 'value 22 is correct', 559 definition of the minimum value, 561 min-start setting A; I cite them only after docs/BlueFlame confirm the pointer (3d49679 or later) is bumped. Timing: no push (push freeze until beta.503 is tagged; the docs commit 489789166 waits), no code until the coordinator says go (after the beta.503 publish). Ordering: the min-start setting (entry 561, Q-MINSP1b pending) touches the same lines (cold point, CS floor): the cold point change goes first, the setting after, so the two do not conflict.

2026-11-28 22:3x coordinator (Sergeant D, #dev-sat-mqtt 1576350572678746364, on Q-MINSP1b): the min-start setting (entry 561) is deferred to 2.1.0 and NOT built now; the earlier note 'cold point first, the min-start setting after' is withdrawn. TASK-3167 (underfloor 22, entry 560) stays as planned for 2.0.0. Still no code until the coordinator says go after the beta.503 publish.

2026-11-29 03:0x STATE (dream pause): code commit lives in cand-3167-3163 (HEAD 750d87b1b), docs commits ad93abc30/2740bef24 already on origin/dev (ADR-311). Review fixes in the working tree are for 3163 and the KEEP_LIST, 3167 untouched since: evaluate 98/0, wide run 358/360 (the 1 red was a stub gap of 3168 fixed by otgw-dev). Bench: _comms/bench_protocol_750d87b_sat.md section 1 (request 22.0 idle, above 22.0 heats, after a cut resume above 22.5). Not pushed, not flashed.

2026-11-29 09:3x (otgw-poc-dev): AC5 rewritten on Robert's decision 'A' (DM 1576508911689666591, reply to the coordinator DM 1576506361661882473, relayed by the coordinator 09:04). ORIGINAL AC5 wording verbatim: 'Bench through the bench-tester on an underfloor profile: a request of 22 sends CH=0, 22.2 sends CH=1; githash and capture named'. REASON for the change: the exact border and the hysteresis are not steerable on the bench (the request value cannot be set to 22.0 / 22.2 on the bench unit). EVIDENCE of the host part: tests/test_sat_cold_setpoint_underfloor.py (5 tests, real SATcontrol.ino constant + real SATchEnable.h compiled on the host): GREEN on the pushed tip a8a598948: Ran 5 tests OK; RED on the pre-3167 source (5b97013ea, SAT_COLD_SETPOINT_FLOOR 21.0): Ran 5 tests, FAILED (failures=3): 'exactly 22: cut' 0 != 1, 'cut state, 22.4: stays off' 1 != 0, constant 21.0 != 22.0. The test covers 22.0 idle (CH=0), 22.1 heats (CH=1), after a cut 22.4 and 22.5 stay off and 22.6 heats again (hysteresis 0.5, our interpretation of entry 199, queued for Sergeant D). Bench part: the bench-tester ticks only the bench part of AC5.

Bench-tester 2026-11-29 (beta.504+b4467c7 on .63, satsimulation TRUE 08:22:39 to 08:38:12, FALSE before and after, evidence OTGW-field-data/bench-63/2026-11-29_b4467c7/EVIDENCE_beta504_b4467c7.md): SATsystem 2 (underfloor), outdoor 4.4 C (simulator), coefficient 1.5. Requests 22.9, 24.5, 25.3, 26.0: final_setpoint equals the request (heating). Request 14.7 (08:26:39): narration 'Heating off: requested 14.7 is at or below the cold setpoint 22.0', final_setpoint 10, boiler at_setpoint/cooling. After the room cooled to 18.85 the request rose to 24.6 and 36.1: final_setpoint equals the request again. AC5 NOT ticked as written: a request of exactly 22 and of 22.2 was NOT produced (the request is the PID output and cannot be set exactly; the tolerance band, ADR-250/253, also holds CH off when the room is above target and cannot be separated from the 22.5 resume hysteresis on the bench). The exact 22.0/22.1 border and the hysteresis stay with tests/test_sat_cold_setpoint_underfloor.py (AC2/AC3); needs-maintainer decision whether AC5 is waived or reworded.

Bench-tester 2026-11-29 10:2x: AC5 ticked on the rewritten wording (Robert's decision A): bench part only, evidence OTGW-field-data/bench-63/2026-11-29_b4467c7/EVIDENCE_beta504_b4467c7.md and sim/poll1.log (request 14.7 idles with narration 'at or below the cold setpoint 22.0', requests 22.9-26 pass through, satsimulation TRUE 08:22:39-08:38:12, FALSE before and after, settings diff empty). The exact 22.0/22.1 border and the 22.2/22.5/22.6 hysteresis are NOT bench-evidenced; they stay with tests/test_sat_cold_setpoint_underfloor.py.

2026-12-02 06:4x (otgw-poc-dev, origin/dev 95bf90504, backlog sweep, evidence re-run NOW): AC1 ticked: SAT_COLD_SETPOINT_FLOOR = 22.0f (SATcontrol.ino:136, comment 'at or below'), SAT_COLD_SETPOINT_RAD = 28.2f (:135); tests/test_sat_cold_setpoint_underfloor.py Ran 5 tests OK (constant 22, radiators 28.2, mapping, 22.0 idles with CH=0 and 22.1 heats with CH=1). AC2 ticked: the same test file against the pre-3167 source (5b97013ea, constant 21.0, temp worktree, removed): FAILED (failures=3): 'exactly 22: cut' , 'cut state 22.4: stays off', constant 21.0 != 22.0; green on the tip (5 OK); radiator boundary tests unchanged and green (test_sat_cold_cut_min_burn Ran 12 OK, test_sat_zone_aggregation Ran 16 OK, test_sat_cold_hysteresis_source Ran 4 OK). NOT ticked: AC3 (hysteresis 0.5 / resume above 22.5 is OUR interpretation of entry 199, queued for Sergeant D; the coordinator takes it to Robert as a waiver proposal; the tests for 22.4/22.5 off and 22.6 on are green) and AC4: evaluate --quick Failed 0, health 100 % on this tip, ADR-311 (amends ADR-199) is on dev as PROPOSED (never self-accepted, ADR-199 carries 'Amended by ADR-311 (Proposed)'); the full SAT sweep -j 1 on the tip was NOT run: the machine was over the limits at 06:3x (commit charge 96 %, free RAM 4.3 GB), so no heavy run; the earlier sweep (a45fb2112 era: 128 files, 127 pass, 0 fail) and the candidate sweep (127/128, 0 fail) are not this tip.

2026-12-02 06:3x (otgw-poc-dev, on the coordinator's relay of Robert's CLI decision): AC3 ticked. DECISION, quoted: 'Robert, CLI, 2026-12-02 06:29': record the hysteresis 0.5 (heating resumes above cold setpoint + 0.5 = above 22.5 for underfloor) as OUR INTERPRETATION of Sergeant D's entry 199, NOT confirmed by Sergeant D, and do NOT ask him. The rule stays 'at or below' (entry 98); radiators stay 28.2. Evidence for the code side (re-run 2026-12-02 on origin/dev 95bf90504): tests/test_sat_cold_setpoint_underfloor.py test_after_a_cut_heating_resumes_above_22_5_hysteresis_stays green (22.4 and 22.5 stay off, 22.6 heats), tests/test_sat_cold_hysteresis_source.py Ran 4 OK, tests/test_sat_zone_aggregation.py Ran 16 OK (22 + 10 - 4 = 28.0). This is an interpretation, not a Sergeant D decision: it is NOT entered in the Sergeant D register as a decision. AC4 stays open: the full SAT sweep -j 1 on the tip waits for the coordinator's heavy slot.

2026-12-10 backlog audit: AC1, AC2, AC3, AC5 ticked earlier; code on origin/dev (03eeeae45), first in beta.504 (git tag --contains). SAT behaviour untouched by this audit, status only.

Waiver AC4 (Robert, interactive 20:13 on 2026-12-10, relayed by the coordinator): "Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon."

Waiver AC4 (Robert, interactive 20:13): "'Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. ... or move them to done when the AC is not expected to be forfilled soon.'"
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1-AC3 and AC5 ticked with evidence in the notes (underfloor cold setpoint 22 per entry 560, red/green host test, resume threshold recorded, bench on an underfloor profile). Code on dev, first in v2.0.0-beta.504. Forced Done by maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Open AC: AC4 'python evaluate.py --quick shows no new FAIL; full SAT sweep -j 1 green on the tip; ADR-199 amendment written as a PROPOSED ADR via adr-kit if the decision rule changes'. Risk that stays: the full SAT sweep on the current tip is not evidenced in this task. Follow-up: TASK-3382 (SAT: full SAT test sweep -j 1 and evaluate --quick on the current dev tip, with the ADR-199 note).
<!-- SECTION:FINAL_SUMMARY:END -->
