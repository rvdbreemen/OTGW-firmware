---
id: TASK-3160
title: >-
  SAT 5.1.0 alignment: k, a PWM cycle under 3 min that looked too cold is
  uncertain
status: Done
assignee: []
created_date: '2026-11-28T17:55:00Z'
updated_date: '2026-12-06T22:24:46Z'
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
- [ ] #1 Host test red on the code before the change, green after (test name in the notes)
- [ ] #2 Bench by otgw-bench-tester in an approved SAT simulation window, result in the notes; BlueFlame informs Sergeant D afterwards
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: f06b17530 on origin/dev, tag v2.0.0-beta.503; ADR-307 decision 4 Commits: f06b17530. Earliest beta tag: v2.0.0-beta.503. Reason: Short PWM cycle with underheat is UNCERTAIN: implemented and shipped. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
