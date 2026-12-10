---
id: TASK-3377
title: >-
  Three SAT host tests red on origin/dev: stale CS sender inventory (TASK-3328)
  and stale pid_resets stub (TASK-3340)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-10T18:28:30Z'
updated_date: '2026-12-10T18:37:14Z'
labels:
  - sat
  - tests
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1314000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
test_sat_ceiling_paths and test_sat_lowload_contract LL-014 count the CS senders in SATcontrol.ino; the TASK-3328 fault stop added one satSendCS(10.0f). test_sat_pid_resets compiles the real updateSetting() SATenabled branch, which TASK-3340 changed to call satFollowAdoptPendingNext with bFollowThermostat and bFollowAdoptPending that the harness stubs lack. Test-only fix, no SAT behaviour change, no bump.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The three tests are red on a clean origin/dev worktree (output quoted)
- [ ] #2 Each red is fixed in the test fixture only and the three tests pass (output quoted)
- [ ] #3 A mutant (fault sender without ceiling audit, or the adopt-pending call removed) still turns the test red
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red on clean origin/dev f3dbdbb13: test_sat_ceiling_paths inventory (1 extra satSendCS(10.0f), added by 125783046 TASK-3328 fault stop), test_sat_lowload_contract LL-014 (delegates to the same inventory), test_sat_pid_resets (host compile: bFollowThermostat, bFollowAdoptPending, satFollowAdoptPendingNext missing from the harness stubs, SATenabled branch changed by 831765fe0 TASK-3340). Stale fixtures, not SAT defects. Fix: test files only, no bump. Green after fix: ceiling_paths 9 passed, pid_resets 17 passed, lowload_contract 34 passed 1 skipped.
<!-- SECTION:NOTES:END -->
