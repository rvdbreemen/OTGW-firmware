---
id: TASK-3377
title: >-
  Three SAT host tests red on origin/dev: stale CS sender inventory (TASK-3328)
  and stale pid_resets stub (TASK-3340)
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T18:28:30Z'
updated_date: '2026-12-11T07:26:04Z'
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
- [x] #1 The three tests are red on a clean origin/dev worktree (output quoted)
- [x] #2 Each red is fixed in the test fixture only and the three tests pass (output quoted)
- [x] #3 A mutant (fault sender without ceiling audit, or the adopt-pending call removed) still turns the test red
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Red on clean origin/dev f3dbdbb13: test_sat_ceiling_paths inventory (1 extra satSendCS(10.0f), added by 125783046 TASK-3328 fault stop), test_sat_lowload_contract LL-014 (delegates to the same inventory), test_sat_pid_resets (host compile: bFollowThermostat, bFollowAdoptPending, satFollowAdoptPendingNext missing from the harness stubs, SATenabled branch changed by 831765fe0 TASK-3340). Stale fixtures, not SAT defects. Fix: test files only, no bump. Green after fix: ceiling_paths 9 passed, pid_resets 17 passed, lowload_contract 34 passed 1 skipped.

2026-12-11 AC3 mutant run (otgw-dev), tip 4d1c4ebe6 plus the strengthened pid_resets test. Fixture reverted (the two test files taken from 4d1c4ebe6^ and run against the current src): test_sat_ceiling_paths FAIL, 1 of 9 (the CS sender inventory is one short: the fault stop satSendCS(10.0f) is not in the audited list); test_sat_pid_resets setUpClass host compile error C2039 (bFollowAdoptPending and bFollowThermostat are not members of the stubbed structs). Source mutants (copies of src through the OTGW_SAT_INO and OTGW_SETTINGS_INO overrides): an extra unaudited satSendCS(11.0f) right after the fault stop turns test_sat_ceiling_paths red (inventory lists differ) and test_sat_lowload_contract LL-014, which delegates to the same inventory, red (1 test, 48.7 s).

Finding while running the mutants: removing the satFollowAdoptPendingNext assignment from the SATenabled branch of settingStuff.ino left test_sat_pid_resets GREEN (17 tests OK). The fixture of d123de8d8 only made the harness compile; nothing observed bFollowAdoptPending, so AC3 was not true for that mutant. Fix, tests only: the snapshot line prints adopt=, and two tests were added: test_hvac_on_arms_the_follow_adopt_pending_flag (SAT off to on with follow-thermostat on arms it, entries 611 and 614) and test_hvac_already_on_arms_nothing. Result: the real source 19 tests OK; with the call removed test_hvac_on_arms_the_follow_adopt_pending_flag FAILS (('0', '0') != ('0', '1')). python evaluate.py --quick on this tip: exit 0, 104 passed, 0 failed, 0 warnings.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
TASK-3377 done, tests only (no src, no gitlink). AC1: red on clean origin/dev f3dbdbb13 before the fix: test_sat_ceiling_paths (CS sender inventory, 1 extra satSendCS(10.0f) from TASK-3328 commit 125783046), test_sat_lowload_contract LL-014 (same inventory), test_sat_pid_resets (host compile: TASK-3340 follow-adopt fields missing from the stubs); output in the notes. AC2: fixtures fixed in the tests only, pushed as 4d1c4ebe6: test_sat_pid_resets 17 OK, test_sat_ceiling_paths 9 OK, test_sat_lowload_contract exit 0 (runtime 1087 s, no missing LL ids), evaluate --quick 104 passed 0 failed. AC3: reverting each fixture turns its test red again (ceiling_paths FAIL 1 of 9, pid_resets compile error C2039); an extra unaudited CS sender turns test_sat_ceiling_paths and LL-014 red; the adopt-pending-call-removed mutant first stayed green in pid_resets, so two observing tests were added, after which that mutant is red (real source 19 OK). Not verified: the full tests folder (not run, only the three files and the neighbours named in the notes). Follow-up: none.
<!-- SECTION:FINAL_SUMMARY:END -->
