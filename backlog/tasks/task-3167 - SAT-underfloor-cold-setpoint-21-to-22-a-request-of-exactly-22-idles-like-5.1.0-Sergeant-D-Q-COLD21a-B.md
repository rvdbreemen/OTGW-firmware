---
id: TASK-3167
title: >-
  SAT: underfloor cold setpoint 21 to 22, a request of exactly 22 idles like
  5.1.0 (Sergeant D, Q-COLD21a = B)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-11-28T21:25:00Z'
updated_date: '2026-11-29T02:05:00Z'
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
- [ ] #1 The underfloor cold setpoint is 22 (SAT_COLD_SETPOINT_FLOOR, SATcontrol.ino:136, satGetColdSetpoint :449-453); radiators stay 28.2; the rule stays 'at or below' (entry 98), so exactly 22 idles and CH is off, heating only above 22; 5.1.0 citation heating_control.py:90 and :310, const.py:41 (tag 9c2fad9a7)
- [ ] #2 A host test is red on the old code (request 22 underfloor heats, CH=1) and green on the fix (idles, CH=0; 22.1 heats); radiator boundary tests unchanged and green
- [ ] #3 The resume threshold after a cold cutoff is decided and recorded: entry 199 hysteresis 0.5 stays (resume above 22.5) unless Sergeant D says otherwise; tests/test_sat_zone_aggregation.py and every other test naming 21.0 updated
- [ ] #4 python evaluate.py --quick shows no new FAIL; full SAT sweep -j 1 green on the tip; ADR-199 amendment written as a PROPOSED ADR via adr-kit if the decision rule changes (never self-accepted)
- [ ] #5 Bench through the bench-tester on an underfloor profile: a request of 22 sends CH=0, 22.2 sends CH=1; githash and capture named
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
<!-- SECTION:NOTES:END -->
