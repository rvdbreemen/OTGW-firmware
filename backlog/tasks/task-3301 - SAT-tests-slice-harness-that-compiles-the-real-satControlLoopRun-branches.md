---
id: TASK-3301
title: 'SAT tests: slice harness that compiles the real satControlLoopRun branches'
status: Done
assignee:
  - '@otgw-poc-dev'
created_date: '2026-12-07T04:53:10Z'
updated_date: '2026-12-07T20:00:58Z'
labels: []
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1273000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Today satControlLoopRun cannot be sliced by the host harness, so its branches are tested by source greps only (rules 11 to 16 and 26 of the rule to test map). Build a harness that compiles the real branches from SATcontrol.ino and drive them. No change of SAT behaviour, tests only. Source: docs/sat/sat-msgid-inventory.md section Rule to test map (TASK-3181 AC3), origin/dev e9acbee35.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A host harness compiles the real satControlLoopRun branches: boiler fault skip (SATcontrol.ino:8581-8587), hot water (:8527 satSendMMDuringDhw), PWM at-max exit to continuous (:8797-8801), cold override CS to SAT_MIN_SETPOINT (:8887-8891), tolerance band input _sat_tolErr (:8723), diagnostic events caller (:8896-8912), with line numbers re-checked on the then current origin/dev
- [x] #2 One test per branch asserts an output of the real code (command sent or not, mode, CH bit), not a source grep
- [x] #3 Each new test goes red on a mutant of the code it targets (mutant diff and the red run quoted in the task notes) and green on the real code
- [x] #4 python scripts/run_tests.py on the new test files is green and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Finding: satControlLoopRun is already compiled whole by tests/sat_loop_build.py plus tests/sat_loop_driver.inc (test_sat_loop_integration.py), so no new slicing is needed; what is missing is the boiler model driving the six branches (the harness LIMITS say: no DHW draw, no fault flag). Plan: new tests/test_sat_loop_branches.py reuses sat_loop_build.assemble with a text-patched COPY of the driver (the shared driver is not edited) that adds commands dhw, fault and any cold/room drive needed; one scenario per branch, each asserting an output of the real code (command on the wire, MODE event, snapshot field): (1) boiler fault bit 0 of the slave status: no CS/CH/MM sent while set and control resumes after; (2) DHW bit 2: MM=100 goes out once per draw (satSendMMDuringDhw), CS/CH not resent; (3) PWM at-max exit to continuous; (4) cold override CS to SAT_MIN_SETPOINT; (5) tolerance band input _sat_tolErr; (6) diagnostic events caller. Each gets a mutant (text edit of an in-memory copy of SATcontrol.ino, src/ never written) that must turn the scenario red; green on real code. Task line numbers are stale on origin/dev 1a365aceb (fault skip now SATcontrol.ino:8609-8614, DHW branch :8527-8559, tolErr :8751), re-checked per branch. Tests only, no src change, no build or flash.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-07 20:3x otgw-poc-dev, lane lane/poc-3301 off origin/dev 1a365aceb. New tests/test_sat_loop_branches.py: reuses sat_loop_build.assemble (whole SATcontrol.ino, SATcycles.ino, SATpid.ino and the PIC queue, as test_sat_loop_integration.py) with a text-patched COPY of sat_loop_driver.inc (new commands fault, dhw, noignite, snapx); the shared driver and src/ are untouched. Seven scenarios, each asserting an output of the real code (command on the wire, MODE event, snapshot field), line numbers re-checked on 1a365aceb: boiler fault skip SATcontrol.ino:8609-8614, DHW branch :8527-8559 with satSendMMDuringDhw :8229, PWM at-max exit :8825-8829, cold override :8923-8927, tolerance band input _sat_tolErr :8751, diag events caller :8929-8942 (no ignition via d.chAsked, heating failure via d.atMax).

Green on the real code: python scripts/run_tests.py -j 1 test_sat_loop_branches test_sat_loop_integration -> 'PASS 100.6s tests/test_sat_loop_branches.py (14 tests)', 'PASS 125.4s tests/test_sat_loop_integration.py (26 tests)', files 2 passed 2 failed 0. python evaluate.py --quick: Passed 104, Failed 0.

Red on a mutant of each branch (one text edit of an in-memory copy of SATcontrol.ino, MUTANTS dict in the test file): fault: 'if (OTcurrentSystemState.SlaveStatus & 0x01) {' -> 'if (false && (...)) {' RED 'Lists differ: [(780090, CH=1)] != []'. dhw: 'if (hasOTCommandInterface()) satSendMMDuringDhw();' -> 'if (false) ...' RED 'no MM=100 during the hot-water draw'. at-max exit: 'pidOutput >= maxSetpoint &&' -> 'pidOutput >= maxSetpoint + 1000.0f &&' RED 'PWM did not exit to continuous within 60 s'. cold override: 'finalSetpoint = SAT_MIN_SETPOINT;' (cutoff block) -> '+ 7.0f' RED '17.0 != 10.0'. tolerance input: 'satPidError(effectiveTarget, roomTemp)' -> '-satPidError(...)' RED 'band input for a room below the target ... tolErr -0.320'. no ignition: 'd.chAsked = !coldCutoff &&' -> 'd.chAsked = false && !coldCutoff &&' RED "('0','0','0') != ('0','1','1')". heating failure: 'd.atMax = atMax ||' -> 'd.atMax = false && atMax ||' RED "('0','0') != ('0','1')".

Finding on the way, not a defect: during a hot-water draw in PWM mode CS= is still repeated with the held value (36.5 at 724 s and 755 s in the dhw scenario) while CH= is not and MM=100 goes out once. That is the PIC CS keepalive that tests/test_sat_cmd_cache.py already names (dhw draw keeps the keepalive and drops the resend); the new test asserts that CS never changes during the draw, not that none is sent. Not covered here: rule 11 saturation and underheat exits, rule 14 sender internals beyond the cache tests. Laptop-lasttijd: all runs BelowNormal, 100-170 s per file.

Correction of the line numbers in the first note, checked with grep on 1a365aceb: cold override SATcontrol.ino:8915-8918 (not 8923-8927), diag events caller :8929-8939 (not 8929-8942); the others as stated (fault :8609, DHW MM :8555, at-max exit :8825).
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Evidence per AC, session of 2026-12-07, pushed as 8c095f274. AC1: tests/test_sat_loop_branches.py compiles the whole SATcontrol.ino via sat_loop_build and drives fault skip, DHW MM, PWM at-max exit, cold override, tolerance input and diag events (line numbers re-checked on origin/dev 1a365aceb, see notes). AC2: one scenario per branch asserts command on the wire, mode event or snapshot field of the real code, no source grep. AC3: 7 mutants (MUTANTS dict) each turn the same check red with the messages quoted in the notes; real code green (RealCode 7 tests, MutantsRed 7 tests). AC4: python scripts/run_tests.py -j 1 test_sat_loop_branches PASS 171.6 s (14 tests) after rebase on b33b8f5a4; python evaluate.py --quick Passed 104 Failed 0. Not verified: no bench or flash (tests only, no src change); mutants were not re-run after the final rebase because SAT sources and harness were unchanged since 1a365aceb.
<!-- SECTION:FINAL_SUMMARY:END -->
