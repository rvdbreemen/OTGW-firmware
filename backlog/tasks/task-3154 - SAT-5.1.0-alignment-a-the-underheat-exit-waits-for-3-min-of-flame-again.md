---
id: TASK-3154
title: 'SAT 5.1.0 alignment: a, the underheat exit waits for 3 min of flame again'
status: Done
assignee: []
created_date: '2026-11-28T17:28:00Z'
updated_date: '2026-12-06T23:34:45Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1199000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decision: ADOPT 5.1.0. The underheat exit (flow 3.0 C below the request for 180 s, PWM ON phase) also needs the flame to have burned 180 s; at the start of a PWM burn the water is still warming up, so a low flow is no evidence that the boiler is too weak. Source 5.1.0: heating_control.py:446 and :481-486. Our code: satCycleCheckPwmExits in SATcycles.ino (gate removed by ADR-305, entry 456 had it). Conflicting or related entries: 456 (agrees), 517 and 520 (plain March rules). Amends ADR-305 decision 3. Risk low: the earliest exit is about 6 min; saturation (300 s, entry 492) still ends a real shortfall first. Must go BEFORE or together with h (while an ON phase waits for its flame the underheat exit already counts). Part of the SAT 5.1.0 alignment (Robert, coordinator chat 2026-11-28 16:11, register entry 542: align to 5.1.0, ours only where better; the team decides each point). Decision table: OTGW-field-data/_comms/sat_5_1_0_decision_table_2026-11-28.md (architect, revised 16:3x after poc-dev), record ADR-307 (Proposed). 5.1.0 = Alexwijn/SAT tag 5.1.0, commit 9c2fad9, citations custom_components/sat/<file>:<line>; delta docs/sat/alex-sat-5.1.0-delta.md. Rank (ADR-292): our implementation and Sergeant D's recorded decisions first; a conflicting entry is named and Sergeant D is informed afterwards, not asked. The first beta (build 313c4ba) is unchanged by this task. Step 1 order: a then h (a pair), then d1, k, i.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test red on the code before the change, green after (test name in the notes)
- [ ] #2 Replay count: how often the earliest underheat exit moves from about 3 min to about 6 min on the recorded runs, in the notes
- [ ] #3 Bench by otgw-bench-tester in an approved SAT simulation window, result in the notes; BlueFlame informs Sergeant D afterwards
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Commit 3f8f70888 (on origin/dev, earliest tag v2.0.0-beta.503) message, verbatim: "Tests (tests/test_sat_overshoot_sustain.py): new test_underheat_waits_for_180s_of_flame_then_180s_of_underheat (exit at 390 s for a flame that lights at the first tick), test_underheat_never_counts_with_the_flame_off, test_underheat_run_is_cleared_by_a_flame_out_and_waits_for_the_relight and the structural test are red on 313c4ba (4 failures) and green here; the whole file: 81 passed." The tests exist at origin/dev:tests/test_sat_overshoot_sustain.py:409, :417, :422; the gate they exercise is at origin/dev:src/OTGW-firmware/SATcycles.ino:1432-1434 (flameEstablished = satIsFlameOn() && burn >= SAT_UNDERHEAT_FLAME_MIN_MS, constant at :46). Test names are recorded in the commit message, not in the task notes (the task file has no notes section). || AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: analyst proposed tick (OTGW-field-data/_replay_tools/poc_dev_step1/out/TABLE_current_vs_new.md (opened this session), open-loop replay of the real satCycleCheckPwmExits, current 8c73b2d66 vs step-1 tip 7f0840d42: underheat rows gruijter_beta451-452_30.8h "| underheat | 5 | 1 | 0 |", marceld91d_beta452_23.8h "| underheat | 2 | 0 | n/a |", indigo_beta410 both runs "| underheat | 0 | 0 | n/a |". Attributed to point a in OTGW-field-data/_comms/step1_user_visible_for_docs_2026-11-28.md, TASK-3154 section: "The flame wait removes 4 of 5 underheat triggers (gruijter 30.8 h) and 2 of 2 (marceld91d); the saturation exit takes over (+2 and +2); indigo 0 and 0." Caveats: the count is in field-data file Risk that stays: see evidence Proposed follow-up: none || AC3 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for: a bench-tester line on the underheat flame gate in OTGW-field-data/_builds/*.md (grep 'underheat' hits only 2.0.0-beta.504.md:116 (a gruijter log analysis), 2.0.0-beta.540.md:32-33 and 2.0.0-beta.544.md:32 (TASK-3255/3260 pause benches, not this gate)); the beta.504 SAT sim window at 2.0.0-beta.504.md:28 tested the cold setpoint, not this exit. step1_user_visible_for_docs_2026-11-28.md TASK-3154 section says "Not seen on a boiler" and for point h "the simulated flame lights within seconds". No record found of BlueFlame informing Sergeant D for this point. Task file has no notes section. Risk that stays: The flame-age gate is only proven by host tests and an open-loop replay; on a real boiler a flame-on edge that is missed or re-stamped (flame flicker, OT link gaps) could reset satCycleGetFlameOnStartMs() and keep the underheat exit from ever firing, leaving saturation (300 s) as the only PWM exit, or delay the exit beyond about 6 min. Sergeant D may also not know this ADR-305 reversal shipped. Proposed follow-up: none
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 3f8f70888 on origin/dev, tag v2.0.0-beta.503; ADR-307 decision 1 Commits: 3f8f70888. Earliest beta tag: v2.0.0-beta.503. Reason: Underheat exit needs 180 s of flame: implemented and shipped. Replay/bench ACs are process evidence. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
