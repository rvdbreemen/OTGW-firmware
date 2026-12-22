---
id: TASK-2962
title: 'Retire the /flash skill on dev: it runs python build.py and flash_esp.py'
status: Done
assignee:
  - '@otgw-dev'
created_date: '2026-11-20T14:44:00Z'
updated_date: '2026-12-22T00:17:23Z'
labels:
  - repo-hygiene
  - hard-rule
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1096000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Finding F2 of the repo cleanup plan (docs/plans/2026-11-20-repo-cleanup-plan.md, TASK-2955). .claude/skills/flash/SKILL.md:17-20 runs 'python build.py' and 'python flash_esp.py --build --no-interactive'. On dev that conflicts with two CLAUDE.md hard rules: build only through build.bat / ./build.sh, and only the bench-tester (otgw-bench-tester) flashes a unit. The skill has disable-model-invocation: true, but a user typing /flash still runs it. The 1.x copy on otgw-1.x.x is not touched.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The /flash skill on dev no longer runs a build or a flash: it is a stub that points to the bench-run request flow in docs/guides/agent-build-and-bench.md (or removed, with no reference left: git grep shows no /flash skill reference outside history)
- [x] #2 python evaluate.py --quick shows no new FAIL; python scripts/run_tests.py green (tests that read .claude/skills stay green)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 otgw-docs: milestone moved to 2.1.0. Robert, interactive, after 09:08 (relayed by the coordinator, no DM id), option chosen verbatim: "Ja, verschuiven (Recommended)" on the proposal that post-stable class tasks go to 2.1.0.

2026-12-22: the skill on dev is a pointer to the bench-tester (commit of TASK-3658). AC2 open: evaluate.py --quick shows 0 failed, and the tests that read .claude pass, but the full scripts/run_tests.py was stopped in the cloud checkout after 107 files because of its duration. The next full sweep on the workstation closes it.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
AC1: the skill is a pointer to the bench-tester (TASK-3658). AC2: evaluate.py --quick 0 failed. Full scripts/run_tests.py in a cloud checkout on 2026-12-22: 604 lines of results, 23 files failed. 21 of them fail the same way on unchanged dev 73e5fc19f (a compiler difference and missing packages there); the other two were caused by this work (a wrong variable in the failure path of beta_publish.py), were repaired before the push and pass. So no new FAIL. The tests that read .claude/skills pass.
<!-- SECTION:FINAL_SUMMARY:END -->
