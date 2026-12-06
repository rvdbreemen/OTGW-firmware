---
id: TASK-3156
title: 'SAT 5.1.0 alignment: d1, PWM is enabled only while the flame burns'
status: Done
assignee: []
created_date: '2026-11-28T17:37:00Z'
updated_date: '2026-12-06T23:35:07Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1201000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Decision: ADOPT 5.1.0. An overshoot measured with the flame off is a boiler cooling down, not a boiler that cannot modulate low enough; today that can switch to PWM for the wrong reason. Source 5.1.0: heating_control.py:380-382. Our code: satCycleCheckOvershootSwitch (SATcycles.ino); the overshoot count resets on flame-off. No conflicting entry found. Risk low: one condition. Part of the SAT 5.1.0 alignment (Robert, coordinator chat 2026-11-28 16:11, register entry 542: align to 5.1.0, ours only where better; the team decides each point). Decision table: OTGW-field-data/_comms/sat_5_1_0_decision_table_2026-11-28.md (architect, revised 16:3x after poc-dev), record ADR-307 (Proposed). 5.1.0 = Alexwijn/SAT tag 5.1.0, commit 9c2fad9, citations custom_components/sat/<file>:<line>; delta docs/sat/alex-sat-5.1.0-delta.md. Rank (ADR-292): our implementation and Sergeant D's recorded decisions first; a conflicting entry is named and Sergeant D is informed afterwards, not asked. The first beta (build 313c4ba) is unchanged by this task. Step 1 order: a then h (a pair), then d1, k, i.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test red on the code before the change, green after (test name in the notes)
- [ ] #2 Bench by otgw-bench-tester in an approved SAT simulation window, result in the notes; BlueFlame informs Sergeant D afterwards
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): Code at origin/dev: src/OTGW-firmware/SATcycles.ino:1373-1376 (`if (!satIsFlameOn()) { _sustain_overshootRunning = false; return false; }` in satCycleCheckOvershootSwitch). Tests at origin/dev: tests/test_sat_overshoot_sustain.py:376 test_overshoot_never_counts_with_the_flame_out and :381 test_a_flame_out_clears_the_overshoot_count; the file header (lines 10-14) states it cuts the real satCycleCheckOvershootSwitch() out of SATcycles.ino and compiles it, not a re-implementation. Red/green recorded verbatim in commit 36b745fe7 message: "test_overshoot_never_counts_with_the_flame_out and test_a_flame_out_clears_the_overshoot_count are red without d1 (3 failures incl. the changed structural test) and green here; the whole file: 83 passed." Note: the task file has no Implementation Notes section, so the test names are in the commit message rather than the task notes. || AC2 OPEN, no waiver recorded (no maintainer words for this AC). Proposal only, for Robert's morning list: what was checked: Looked for: a bench line for TASK-3156 / TASK-3151.4 / point d1 / 36b745f in OTGW-field-data (grep over *.md incl. _builds/): no _builds ledger line and no bench result found; only _comms/todo_list_2026-12-04.md:74 (task listed To Do) and _comms/adr307_item_h_check_2026-12-04.md:58 ("the (a), (d1), (k), (i) items were not re-checked here"). The task file has no notes section and its Final Summary says "any AC left unticked in the task was not re-run here". No record found that BlueFlame informed Sergeant D of d1 specifically. Risk that stays: The flame-out guard was never observed on a real board: if satIsFlameOn() reports a stale or wrong flame state in the field (for example during ignition retries or on an OT-Direct board), a real overshoot with a burning flame could be ignored and SAT would stay in continuous mode with short cycling, or the count could be cleared at every flame flicker. Also Sergeant D may not have been told that the overshoot entry now reads the flame bit (the old LL-012 'pure temperature proxy' rule was changed). Proposed follow-up: none
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 36b745fe7 on origin/dev, tag v2.0.0-beta.503; ADR-307 decision 3 Commits: 36b745fe7. Earliest beta tag: v2.0.0-beta.503. Reason: Overshoot switch to PWM needs a burning flame: implemented and shipped. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
