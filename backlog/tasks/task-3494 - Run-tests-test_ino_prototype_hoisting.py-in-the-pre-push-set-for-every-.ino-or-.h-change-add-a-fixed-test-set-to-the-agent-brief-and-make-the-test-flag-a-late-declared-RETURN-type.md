---
id: TASK-3494
title: >-
  Run tests/test_ino_prototype_hoisting.py in the pre-push set for every .ino or
  .h change, add a fixed test set to the agent brief, and make the test flag a
  late-declared RETURN type
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T05:58:17Z'
updated_date: '2026-12-17T13:03:11Z'
labels:
  - process
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1401000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Source: retro OTGW-field-data/_retro/2026-12-17.md finding 4 (updated), corrected by poc-dev through the coordinator on 2026-12-17. Incident: the first build of TASK-3429 failed on an Arduino prototype hoist (parameter RestHoldPool in restHoldFillTo(RestHoldPool& ...), return type RestHoldResult). Facts: the existing test tests/test_ino_prototype_hoisting.py (since f31b5a97b, TASK-1885) DOES fail on the lane state a5f9dd1ab; it was not run, because the lane picked its tests by 'files that read restAPI.ino or openapi.yaml'. The architect's own read of origin/dev 63c5d7fe3 agrees on the wiring: a grep of .githooks and scripts finds no call of the test, and .githooks/pre-push runs only the orphaned-test-reference check (TASK-3331). Separately, the test does not look at RETURN types: FUNC_RX (lines 30 to 31) reads the parameter list only and TYPE_RX (line 29) matches 'struct|class|enum [class] Name {' only; the retro and poc-dev report that RestHoldResult was not flagged. The lane landed as 71541dd41 (2026-12-16 23:48, same subject as a5f9dd1ab). Three parts: (a) wiring in pre-push; (b) an agent-brief line; (c) a small test extension. Whether a 'typedef struct {...} Name;' needs the same handling is not shown by this incident: decide inside the task and record it. Estimate from the retro: 30 min for (a). Owner: poc-dev. No src change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Check done and written in the task notes: the test run on the lane's header and .ino state of the failing first build (a5f9dd1ab or its parent) with OTGW_FW_DIR set, and the result (missed the case, or not run); quote command and exit code
- [x] #2 The test also finds a function whose RETURN type is a struct, class or enum declared later in an .ino, and a type declared as 'typedef struct {...} Name;'; red on the old test with the TASK-3429 shape (parameter type RestHoldPool, return type RestHoldResult, declared after the first function), green after the fix and after adding an explicit declaration before the definition
- [x] #3 The test is in the pre-push set (.githooks/pre-push) and runs when the push touches src/OTGW-firmware/*.ino or *.h; a push of an .ino change that introduces the failing shape is refused (red), the fixed shape passes (green); a push with no .ino or .h change does not run it
- [x] #4 python scripts/run_tests.py shows no new failure; the Final Summary names what was not verified
- [x] #5 (a) tests/test_ino_prototype_hoisting.py runs in .githooks/pre-push for every push that touches src/OTGW-firmware/*.ino or *.h; a push with no .ino or .h change does not run it. Red then green: the old tip a5f9dd1ab, exported with git archive into a scratch folder and tested with OTGW_FW_DIR set (or pushed in a scratch clone), is refused by the hook; 71541dd41 passes. Quote both commands and exit codes
- [x] #6 (b) The agent brief (the file poc-dev and the other developers read for test selection) gets one line: select tests by changed paths PLUS a fixed set that always runs: test_ino_prototype_hoisting, the progmem_assets_deflated test and the no_hardcoded test; the three file names are checked to exist on origin/dev at the time of the change
- [x] #7 (c) The test also flags a function whose RETURN type is a struct, class or enum declared later in an .ino than the first function definition and without an explicit declaration before its definition; red on the old test with the TASK-3429 shape (return type RestHoldResult), green after an explicit declaration is added; the existing parameter case stays red and green as before; whether typedef struct is handled is decided and recorded in the notes
- [x] #8 python scripts/run_tests.py shows no new failure; the Final Summary names what was not verified (for example a real push through the hook)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Evidence 2026-12-17. AC1: the test run on the tree of the failing first build (git archive a5f9dd1ab, OTGW_FW_DIR set): old test file exit 1, it names restHoldFillTo and restHoldRelease (parameter RestHoldPool); the old test did not name restHoldFill (return type RestHoldResult); it was not run on the lane because tests were selected by files that read restAPI.ino. AC2/AC7: tests/test_ino_prototype_hoisting.py reads the return type (FUNC_RX group 1) and typedef struct/enum/class Name (TYPEDEF_RX); on the a5f9dd1ab tree it now lists all three functions incl. 'static RestHoldResult restHoldFill', on origin/dev it is green, 5 fixture tests (parameter, return type, typedef return and parameter, explicit declaration clears both, plain and early types pass) 7 tests OK. Decision typedef: handled, same rule as struct. AC3/AC5: scripts/check_ino_hoisting_pre_push.py + a 4th check in .githooks/pre-push: exports src/OTGW-firmware of the PUSHED commit and runs the test; runs only when the range changes src/OTGW-firmware/*.ino or *.h; main, release/*, deletes and tags skipped. Old tip a5f9dd1ab through the check: exit 1 refused; 71541dd41: exit 0. tests/test_check_ino_hoisting_pre_push.py 4 OK on the new hook; with the old pre-push text 3 of 4 fail (0 != 1: the bad shape passes). AC6: one bullet Test selection in docs/guides/agent-build-and-bench.md with the three names (test_ino_prototype_hoisting.py, test_progmem_assets_deflated.py, tests/webui/i18n-no-hardcoded.test.mjs; all three exist on origin/dev). AC4/AC8 open: the full run_tests.py sweep has not run; not verified: a real git push through the live hook (tested with the hook run in scratch repos and the script on the two real commits).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Sweep evidence (AC4 and AC8): full python scripts/run_tests.py -j 2 on a fresh worktree at origin/dev ef2ac90fd, run sweep_ef2ac90fd_2026-12-17, 2026-12-17 12:27 to 13:59: files 572, passed 570, failed 0, timeout 0, skipped 2, 5544.7 s. tests/test_check_ino_hoisting_pre_push.py ran in it: 4 tests PASS.

Not shown: no real push through the live pre-push hook; red-on-old of the hoisting check was shown earlier in this task, not re-run in the sweep; no unit or bench run. Code: tooling, no beta.

Limit of the sweep evidence: the run base ef2ac90fd does NOT contain the TASK-3269 src change (0811b1800); no red-on-old, no live-hook push, no unit run, host only.
<!-- SECTION:FINAL_SUMMARY:END -->
