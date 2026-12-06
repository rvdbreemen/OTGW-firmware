---
id: TASK-3158
title: >-
  SAT 5.1.0 alignment: d2, decide by replay: PWM entries within 5 min after a
  request drop, indigo + gruijter, old rule vs 300 s look-back
status: Done
assignee: []
created_date: '2026-11-28T17:48:00Z'
updated_date: '2026-12-06T23:35:28Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1203000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Point d2: 5.1.0 compares the overshoot with the highest request of the last 300 s (heating_control.py:388, :407-415), ours compares with the current request (entry 497, Q-456e A, kept without data). The architect and poc-dev disagree and neither has evidence: decision = KEEP OURS UNTIL A MEASUREMENT DECIDES. Measurement (host replay, no firmware change): in the archived captures (indigo_light, gruijter) count the PWM entries that start within 5 min after a request drop of more than the margin, and compare with what the 300 s look-back would have done. If the look-back removes entries that ended through underheat or saturation, adopt it (then a medium risk task: bench a request drop); if not, keep ours. Conflicting entries: 497, 407. Part of the SAT 5.1.0 alignment (Robert, coordinator chat 2026-11-28 16:11, register entry 542: align to 5.1.0, ours only where better; the team decides each point). Decision table: OTGW-field-data/_comms/sat_5_1_0_decision_table_2026-11-28.md (architect, revised 16:3x after poc-dev), record ADR-307 (Proposed). 5.1.0 = Alexwijn/SAT tag 5.1.0, commit 9c2fad9, citations custom_components/sat/<file>:<line>; delta docs/sat/alex-sat-5.1.0-delta.md. Rank (ADR-292): our implementation and Sergeant D's recorded decisions first; a conflicting entry is named and Sergeant D is informed afterwards, not asked. The first beta (build 313c4ba) is unchanged by this task. Step 1 order: a then h (a pair), then d1, k, i.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Replay count on the indigo and gruijter captures with both rules, in the notes
- [x] #2 Decision adopt or keep ours with the numbers, and an implementation task if adopt
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 00:29 otgw-architect, AC audit of the triage closure (workflow wf_0267552a-6a1, skeptic re-check of each tick; citations re-opened on origin/dev 2026-12-07 00:1x): AC1 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): OTGW-field-data/_replay_tools/poc_dev_step1/out/D2_count.md:1-7 holds the per-capture table (gruijter_30.8h, marceld91d, indigo_2026-11-22, indigo_2026-11-24) with both rules: column 'the old rule fires there (flow >= req + 3.0)' and 'look-back would NOT fire (flow < max300 + 3.0)'; line 7: '| **total** | 88 | 38 | 31 | 24 | 2 | 12 | 10 |', followed by the 24 affected entries listed one by one. Same numbers recorded on origin/dev in docs/adr/ADR-307-...md:139-142 ('88 recorded PWM entries; 38 had a request drop of at least 0.5 C in the 300 s before; the current rule fires on 31 of them', 'The look-back would not fire on 24 of those', 'Of the 24: 2 end in an exit to continuous within 30 min with CH asked, 12 stay in PWM, 10 end with heating off'), commit 4e15ba893 'docs(adr): ADR-307 (d2) decided by the replay count'. Note: the count lives in ADR-307 item 12 and D2_count.md, not in the task's Implementation Notes (the task file has no notes section). || AC2 TICKED. Evidence (checked on origin/dev, recorded runs are from the session that produced them): origin/dev docs/adr/ADR-307-...md:138 criterion set before the replay ('the look-back is adopted only if every entry it removes later ended through underheat or saturation'); :143 '2 of 24 does not meet the criterion. Coordinator decision, 2026-11-28 19:53 laptop time: (d2) is not adopted; entry 497 stays.'; :212 'Adopt (d2). Rejected after the replay: the look-back would have removed 24 PWM entries, and only 2 of them later ended in an exit'; :235 open-question line marked answered. Decision is keep ours, so no implementation task is required. Commit 4e15ba893.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: 4e15ba893 on origin/dev, tag v2.0.0-beta.503; ADR-307 d2 Commits: 4e15ba893. Earliest beta tag: v2.0.0-beta.503. Reason: Measure-and-decide task: replay run, look-back not adopted, decision recorded with numbers. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: any AC left unticked in the task was not re-run here; see the task notes.
<!-- SECTION:FINAL_SUMMARY:END -->
