---
id: TASK-3382
title: >-
  SAT: full SAT test sweep (-j 1) and evaluate --quick on the current dev tip,
  with the ADR-199 note from TASK-3167 AC4
status: Done
assignee:
  - '@claude'
created_date: '2026-12-10T20:01:46Z'
updated_date: '2026-12-15T06:12:45Z'
labels:
  - sat
milestone: 2.0.0
dependencies: []
ordinal: 1316000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-3167 (forced Done by the 2026-12-10 backlog audit). TASK-3167 AC4 asked for 'python evaluate.py --quick shows no new FAIL; full SAT sweep -j 1 green on the tip; ADR-199 amendment written as a PROPOSED ADR via adr-kit if the decision rule changes'. No full sweep on a tip is evidenced in that task. Status check only: no SAT behaviour change.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The full tests folder sweep with -j 1 is green on a named tip commit of origin/dev (counts quoted: files, passed, failed, skipped)
- [x] #2 python evaluate.py --quick shows no new FAIL on that tip
- [x] #3 The result is written to this task, including the ADR-199 note from TASK-3167 AC4 (amendment as a Proposed ADR via adr-kit only if the decision rule changed, otherwise a line saying it did not)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Sweep 2026-12-15 on origin/dev 67b73573a (worktree wt-3382-sweep, detached; log copied to OTGW-field-data/_comms/sweep_origin-dev_67b7357_2026-12-15.md). Command: python -u scripts/run_tests.py -j 1, then python evaluate.py --quick.
Result: files 555, passed 552, failed 1, timeout 0, skipped 2, total time 10,120.3 s; run_tests exit 1.
evaluate.py --quick: passed 106, warnings 0, failed 0, info 7, health 100.0 %.
The one failure is pre-existing on the tip and unrelated to the current lanes: tests/test_release_assets_3116.py OldTools.test_empty_dir_1x_sh_never_reaches_the_download_branch, AssertionError 1 != 2 (the 1.x flash_otgw.sh at v1.7.10 exits 1 in an empty dir where the test documents 2; the download branch is unreachable either way). Filed as TASK-3448.
ADR-199 note (TASK-3167 AC4): the decision rule did not change in this task, so no Proposed ADR via adr-kit. The amendments that do exist are already Accepted: ADR-311 (underfloor cold setpoint 22.0) and ADR-322 (no underfloor hysteresis, resume above 22.0); ADR-199 itself still carries 21.0 in its body, which those two supersede. No new ADR was written.
AC #1 cannot be ticked: the sweep is not green because of that one test; the tip is otherwise clean. AC #2 and #3 are evidenced above.

Maintainer waiver for AC #1, 2026-12-15, his words verbatim: "Waiver AC1."
Waived AC #1 text: "The full tests folder sweep with `-j 1` is green on a named tip commit of `origin/dev` (counts quoted)."
Why it needs a waiver: on origin/dev 67b73573a the sweep is 555 files / 552 passed / 1 failed / 0 timeout / 2 skipped, and the one red test (tests/test_release_assets_3116.py, empty-directory FACT 1 != 2 for the 1.x flash_otgw.sh) is pre-existing on the tip and unrelated to this report.
Risk that stays: the tip is not fully green on this machine; a shell-dependent test FACT stays red until TASK-3448 decides whether it is the host bash or a real behaviour change. Nothing about the sweep result itself is unknown.
Follow-up task: TASK-3448.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Full -j 1 sweep on origin/dev 67b73573a: 555 files, 552 passed, 1 failed, 0 timeout, 2 skipped, 10,120.3 s; evaluate.py --quick 106 passed, 0 failed, 7 info, health 100 %. The one failure is tests/test_release_assets_3116.py (OldTools empty-dir test expects exit 2 from the 1.x flash_otgw.sh, gets 1), pre-existing on the tip; AC #1 is waived by the maintainer (2026-12-15, "Waiver AC1."), the risk is named above and the follow-up is TASK-3448. ADR-199 note: the decision rule did not change, so no Proposed ADR; the existing amendments are Accepted ADR-311 (underfloor 22.0) and ADR-322 (no underfloor hysteresis). Report: OTGW-field-data/_comms/sweep_origin-dev_67b7357_2026-12-15.md.
<!-- SECTION:FINAL_SUMMARY:END -->
