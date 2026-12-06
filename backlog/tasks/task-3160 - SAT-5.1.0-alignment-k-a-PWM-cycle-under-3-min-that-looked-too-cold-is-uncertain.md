---
id: TASK-3160
title: >-
  SAT 5.1.0 alignment: k, a PWM cycle under 3 min that looked too cold is
  uncertain
status: Done
assignee: []
created_date: '2026-11-28T17:55:00Z'
updated_date: '2026-12-06T23:35:54Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1205000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decision: ADOPT 5.1.0, PWM branch only. A PWM cycle shorter than 3 minutes has not warmed the water, so judging it too cold is noise; in our firmware that verdict makes SAT leave PWM at flame-off (SATcycles.ino:933-937, :1034-1039). Source 5.1.0: cycles/classifier.py:39-49. No conflicting entry found. Risk low: a verdict only. Part of the SAT 5.1.0 alignment (Robert, coordinator chat 2026-11-28 16:11, register entry 542: align to 5.1.0, ours only where better; the team decides each point). Decision table: OTGW-field-data/_comms/sat_5_1_0_decision_table_2026-11-28.md (architect, revised 16:3x after poc-dev), record ADR-307 (Proposed). 5.1.0 = Alexwijn/SAT tag 5.1.0, commit 9c2fad9, citations custom_components/sat/<file>:<line>; delta docs/sat/alex-sat-5.1.0-delta.md. Rank (ADR-292): our implementation and Sergeant D's recorded decisions first; a conflicting entry is named and Sergeant D is informed afterwards, not asked. The first beta (build 313c4ba) is unchanged by this task. Step 1 order: a then h (a pair), then d1, k, i.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test red on the code before the change, green after (test name in the notes)
- [ ] #2 Bench by otgw-bench-tester in an approved SAT simulation window, result in the notes; BlueFlame informs Sergeant D afterwards
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Commit f06b17530 (ancestor of origin/dev, checked with git merge-base --is-ancestor), subject 'chore(meta): SAT point k, a PWM cycle under 180 s with underheat is UNCERTAIN ...'. Its message records verbatim: 'Tests (tests/test_sat_cycle_classifier.py): the prepared K51 cases (179 s and 60 s UNCERTAIN, 180 s UNDERHEAT_PWM, continuous 60 s UNDERHEAT) are red on d0fab84ff (the code before k) and green here; the whole file: 44 passed, 1 skipped'. Code at origin/dev: src/OTGW-firmware/SATcycles.ino:50 (SAT_UNDERHEAT_VERDICT_MIN_SEC = 180.0f) and :943 (durationSec < SAT_UNDERHEAT_VERDICT_MIN_SEC returns SAT_CYCLE_UNCERTAIN inside the pwmEnabled underheat branch). Tests at origin/dev: tests/test_sat_cycle_classifier.py:358-361 (K51 cases) and :572-579 (test_K51_pwm_underheat_shorter_than_180s_is_uncertain, test_K51_pwm_underheat_at_180s_and_continuous_are_unchanged). The harness compiles the real SATcycles.ino block, not a re-implementation (docstring tests/test_sat_cycle_classifier.py:13-18). Caveat: the test names are in the commit message, not in the task notes (the task file has no notes section). || AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for a bench of point k. OTGW-field-data/bench-61/2026-11-28_step1_57c9bf8/WINDOW_REPORT.md:14 says: 'The PWM case of point k (a PWM burn < 180 s with flow <= request - 3, class=5 instead of class=6 + continuous exit) was NOT exercised.' and :26 'Not verified / open: points a and k (PWM case) on the unit'. The TASK-3255 bench (OTGW-field-data/bench-76/2026-12-04_task3255_1afa098/run_cold1.txt:21) shows 'Flame off: cycle uncertain, 140s on, peak flow 22°C', but that was a cold cutoff (request at or below the cold setpoint), so UNCERTAIN can come from the cold-setpoint test (SATcycles.ino cls:51-52) and does not isolate the k rule. No task notes record a k bench result, and nothing recor Risk that stays: On a real boiler, a short boiler-initiated PWM burn (under 180 s) with a cold tail now gets UNCERTAIN instead of UNDERHEAT_PWM, so PWM is no longer ended. The rule has only been checked in a host test against a modelled tail, not on a unit. If the duration that reaches the classifier differs on the device (for example flame-edge timing or sample gaps), the 180 s gate could fire wrongly or not at all, leaving PWM on through cold cycles or still ending it early. Sergeant D has not been told this point shipped after a bench. Proposed follow-up: none
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: f06b17530 on origin/dev, tag v2.0.0-beta.503; ADR-307 decision 4 Commits: f06b17530. Earliest beta tag: v2.0.0-beta.503. Reason: Short PWM cycle with underheat is UNCERTAIN: implemented and shipped. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
