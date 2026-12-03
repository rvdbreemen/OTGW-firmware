---
id: TASK-3170
title: >-
  Remove the esp32-combo-tlsdyn and esp32-combo-trim PoC envs from dev
  (platformio.ini + build.py targets + 5 tests + 2 docs)
status: To Do
assignee: []
created_date: '2026-11-28T21:58:00Z'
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
