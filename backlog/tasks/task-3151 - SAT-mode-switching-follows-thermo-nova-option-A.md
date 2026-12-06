---
id: TASK-3151
title: SAT mode switching follows thermo-nova (option A)
status: Done
assignee: []
created_date: '2026-11-28T07:35:00Z'
updated_date: '2026-12-06T22:23:37Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1192000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Parent of the SAT mode-switching simplification. Sergeant D chose option A (plain thermo-nova mode switching), entry 517; Robert (maintainer) set priority and scope 3a to 3d in one beta, entries 518 and 519. Plan: OTGW-field-data/_comms/plan_sat_mode_switching_simplify_for_robert_2026-11-28.md and _comms/plan_a_rule_table_2026-11-28.md. Steps: 3a no fail-safe and no one-entry-per-flame, 3b start in continuous with plain restore, 3c thermo-nova margins and drop SATpwmswitchmargin, 3d cleanup of dead code and rules 4a 5 6 7 8. Every step quotes thermo-nova with file:line (also climate.py, Sergeant D entry 520), names the replaced entries, host tests red on old code and green on the fix, bench and soak before the beta. Replay of the two recorded runs on the finished code as evidence.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Steps 3a, 3b, 3c and 3d are Done with evidence each
- [ ] #2 Replay of the recorded runs (gruijter 30.8 h, indigo_light 25 h) on the finished code reports the number of continuous/PWM switches
- [ ] #3 Beta notes block (HOLD in the next-draft) filled from the shipped build
<!-- AC:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Triage 2026-12-06 (coordinator, read-only analyst then skeptic, both against origin/dev e4f3ec5d5). Evidence: V: f3a3ff52c,08d65d6b1,e8ebe36a4,09c10dc5f,313c4ba92 on origin/dev, subjects name TASK-3151.1-3151.4; tag v2.0.0-beta.496 Commits: f3a3ff52c, 08d65d6b1, e8ebe36a4, 09c10dc5f, 313c4ba92. Earliest beta tag: v2.0.0-beta.496. Reason: Plain thermo-nova mode switching (option A) is implemented, merged and shipped in beta.496. Parent AC2/AC3 (replay count, beta notes) and subtask statuses are bookkeeping, not code. Closed on the maintainer instruction (Robert, typed 2026-12-06: "Check each task, if they have the code merge or build in a beta. Then move the task to done. Only, and ONLY if you need external validation using fielddata, and you have te be really sure, you should leave the task and move it to review colom.") Not verified in this triage: Bookkeeping: subtasks 3151.1-3151.4 still To Do; parent AC2 replay count not found.
<!-- SECTION:FINAL_SUMMARY:END -->
