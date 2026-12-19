---
id: TASK-3599
title: >-
  Remove the esp32-combo-tlsdyn and esp32-combo-trim PoC envs from dev
  (platformio.ini + build.py targets + 5 tests + 2 docs)
status: To Do
assignee: []
created_date: '2026-12-19 21:03'
labels:
  - tools
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1207000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The telemetry lane (flip merge) brings two experiment build envs into dev: esp32-combo-tlsdyn (TASK-2901 PoC, pioarduino hybrid compile) and esp32-combo-trim (TASK-2980 mbedTLS trim, custom_sdkconfig). No ADR decides that dev carries them; dev builds esp32-combo only (maintainer 2026-10-29); the flip release never builds them and its size gate stays 98 percent on esp32-combo (measured 96.3 percent of the 2,359,296 B slot on the scratch merge). They are referenced by: platformio.ini ([env:esp32-combo-tlsdyn], [env:esp32-combo-trim]), build.py (TARGETS, TLS_POC_TARGET/TRIM_TARGET, all excludes them, size gate 99 percent for tlsdyn, build.py:136-165, :2518-2519, :3124, :3421-3425), scripts/check_app_size.py (99 percent note), tests/test_tlsdyn_env_config.py, tests/test_trim_env_config.py, tests/test_app_size_check.py, tests/test_app_size_combo_temp_limit.py, tests/test_remote_telemetry_optin.py, docs/diagnostics/telemetry-bench-job.md, docs/diagnostics/telemetry-bench-quickstart.md and .gitignore (sdkconfig.esp32-combo-tlsdyn). Decision 2026-11-28 (coordinator): keep them in the flip merge, do not build them, remove as its own change. A plan B for trimming stays as a note in TASK-2980, not as build config. Check whether scripts/tlsdyn_mbedtls_libs.py and the research branch still need them before deleting.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Both envs, their build.py targets and the tests/docs that only exist for them are removed or rewritten; esp32-combo build and python scripts/run_tests.py stay green (evidence: command and counts)
- [ ] #2 TASK-2980 keeps a note that the trim (plan B) was removed from the build config and where it lives (git history)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Renumbered 2026-12-19 from TASK-3170. Two task files on dev carried TASK-3170: this one (written 2026-11-28T21:58Z in a worktree, first committed on dev in 5d6386be2 on 2026-12-03, the stale-worktree rescue) and 'Docs: refresh the agentic-setup architecture description' (first committed 2026-11-29 07:41 UTC in 56cd93ef8 on claude/funny-franklin-ybf9jh, landed on dev through PR 707). By git's first add (git log -m --diff-filter=A) this file is the later one, and every other reference to TASK-3170 (six commits, PR 707, docs/process/agentic-setup*, tools/agentic-plates/README.md, CHANGELOG, release notes draft) means the docs task, so this file got the next free id. The commit message of 5d6386be2 still names TASK-3170 for this task; commit messages cannot change. Created_date of the original: 2026-11-28T21:58:00Z.
<!-- SECTION:NOTES:END -->
