---
id: TASK-3494
title: >-
  Run tests/test_ino_prototype_hoisting.py in the pre-push set for every .ino or
  .h change, add a fixed test set to the agent brief, and make the test flag a
  late-declared RETURN type
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-17T05:58:17Z'
updated_date: '2026-12-17T06:43:48Z'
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
- [ ] #1 Check done and written in the task notes: the test run on the lane's header and .ino state of the failing first build (a5f9dd1ab or its parent) with OTGW_FW_DIR set, and the result (missed the case, or not run); quote command and exit code
- [ ] #2 The test also finds a function whose RETURN type is a struct, class or enum declared later in an .ino, and a type declared as 'typedef struct {...} Name;'; red on the old test with the TASK-3429 shape (parameter type RestHoldPool, return type RestHoldResult, declared after the first function), green after the fix and after adding an explicit declaration before the definition
- [ ] #3 The test is in the pre-push set (.githooks/pre-push) and runs when the push touches src/OTGW-firmware/*.ino or *.h; a push of an .ino change that introduces the failing shape is refused (red), the fixed shape passes (green); a push with no .ino or .h change does not run it
- [ ] #4 python scripts/run_tests.py shows no new failure; the Final Summary names what was not verified
- [ ] #5 (a) tests/test_ino_prototype_hoisting.py runs in .githooks/pre-push for every push that touches src/OTGW-firmware/*.ino or *.h; a push with no .ino or .h change does not run it. Red then green: the old tip a5f9dd1ab, exported with git archive into a scratch folder and tested with OTGW_FW_DIR set (or pushed in a scratch clone), is refused by the hook; 71541dd41 passes. Quote both commands and exit codes
- [ ] #6 (b) The agent brief (the file poc-dev and the other developers read for test selection) gets one line: select tests by changed paths PLUS a fixed set that always runs: test_ino_prototype_hoisting, the progmem_assets_deflated test and the no_hardcoded test; the three file names are checked to exist on origin/dev at the time of the change
- [ ] #7 (c) The test also flags a function whose RETURN type is a struct, class or enum declared later in an .ino than the first function definition and without an explicit declaration before its definition; red on the old test with the TASK-3429 shape (return type RestHoldResult), green after an explicit declaration is added; the existing parameter case stays red and green as before; whether typedef struct is handled is decided and recorded in the notes
- [ ] #8 python scripts/run_tests.py shows no new failure; the Final Summary names what was not verified (for example a real push through the hook)
<!-- AC:END -->
