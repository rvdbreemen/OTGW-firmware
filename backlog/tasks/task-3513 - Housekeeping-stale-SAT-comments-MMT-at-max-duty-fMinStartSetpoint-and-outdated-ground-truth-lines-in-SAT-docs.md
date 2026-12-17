---
id: TASK-3513
title: >-
  Housekeeping: stale SAT comments (MM=T at max duty, fMinStartSetpoint) and
  outdated ground-truth lines in SAT docs
status: Done
assignee:
  - '@claude'
created_date: '2026-12-17T17:48:00Z'
updated_date: '2026-12-17T21:04:00Z'
labels:
  - housekeeping
  - sat
  - docs
dependencies: []
priority: low
ordinal: 1418000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Item 5 of the 2026-12-17 VTherm comparison report. Comment and doc fixes, no behaviour change: (a) SATcontrol.ino comments near :1238 and :9237 describe MM=T at maximum PWM duty, but satPwmAtMaxDuty() (:1242) has no caller and satComputeMM never returns SAT_MM_T, so MM=T is only sent in the hand-back (entry 505 comment at :9228-9229); (b) SATtypes.h:578 says fMinStartSetpoint is not wired in, but satMinStartFloor/satPreFlameCarryFloor use it (SATcontrol.ino:1294-1321); (c) docs/sat/sat-comparison.md still calls thermo-nova ground truth, against ADR-292/ADR-329 and the 2026-11-21 directive; (d) docs/sat/alex-sat-5.1.0-delta.md row 17 still says underfloor cold hysteresis 0.5, code has 0 (SATcontrol.ino:144).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Comments corrected; build of esp32-combo succeeds with the prerelease bump; host SAT tests unchanged
- [x] #2 sat-comparison.md and alex-sat-5.1.0-delta.md corrected
- [x] #3 python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
AC2 evidence: docs commit 2fde9da63 (sat-comparison.md historical note, alex-sat-5.1.0-delta.md row 17 since TASK-3253). AC3 evidence: python evaluate.py --quick with the changes: 113 checks, 105 pass, 1 warning (SAT reference submodule not checked out, pre-existing, same on the stashed base), 0 fail, exit 0.

AC1 evidence: comments corrected in SATcontrol.ino (satPwmAtMaxDuty no caller since TASK-3143, MM=T only in hand-back) and SATtypes.h:578 (fMinStartSetpoint is used by satMinStartFloor/satPreFlameCarryFloor). bin/bump-prerelease.sh beta.642 -> beta.643. ./build.sh esp32-combo: Build completed successfully, OTGW-firmware-esp32-combo-2.0.0-beta.643+e9dba3a. Host tests: the 23 FAILED files of scripts/run_tests.py (514 pass) fail identically on the base without these changes (stash run): pre-existing container compile issues, no regression; SAT host tests unchanged. Comment-only change: no behaviour change, no bench needed for the logic, but per cadence the src commit waits for Robert/the coordinator before it goes to dev.

Merged to dev as 12efabb71 (PR 719) on Robert's explicit instruction, interactive 2026-12-17: "Merge PR 719 naar dev". No bench run was done for this comment-only change; CI on the PR head ab3710adb was green (pio run -e esp32-combo, evaluate.py --quick, claude-review, CodeQL). beta.643 still needs its alpha-tag post (discord-post-build.sh) by a session with Discord access.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: comments corrected (SATcontrol.ino satPwmAtMaxDuty/_pwm_mmRelease/satSendMM, SATtypes.h:578); prerelease bumped to beta.643; ./build.sh esp32-combo succeeded (2.0.0-beta.643+e9dba3a); run_tests.py 514 pass, the 23 failures are identical on the base (pre-existing). AC2: docs commit 2fde9da63. AC3: evaluate.py --quick 0 FAIL (105 pass, 1 pre-existing warning). Comment-only firmware change.
<!-- SECTION:FINAL_SUMMARY:END -->
