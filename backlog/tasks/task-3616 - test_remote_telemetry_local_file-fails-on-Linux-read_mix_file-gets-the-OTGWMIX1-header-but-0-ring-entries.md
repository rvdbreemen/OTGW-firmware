---
id: TASK-3616
title: >-
  test_remote_telemetry_local_file fails on Linux: read_mix_file gets the
  OTGWMIX1 header but 0 ring entries
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-20T16:00:15Z'
updated_date: '2026-12-20T16:01:43Z'
labels:
  - bug
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 3609000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found 2026-12-20 by otgw-dev-2 while running the g++-only telemetry tests in WSL (they skip on the Windows MSVC host, so no area run there ever ran this file). Run: WSL Ubuntu 24.04, g++ 13.3.0, python3 tests/test_remote_telemetry_local_file.py. On c9ad2000d (origin/dev 2026-12-20 16:57): FAIL test_download_decodes_like_the_upload, 'AssertionError: 0 != 68' at tests/test_remote_telemetry_local_file.py:100 (assertEqual(len(records), len(recs))); the header check before it (the synthetic uid of the harness) passes. On a clean git archive of 398107493 (before TASK-3615; src/OTGW-firmware, tests, tools/remote-telemetry, scripts): same failure, 'AssertionError: 0 != 69'. So not caused by TASK-3615 or TASK-3516. NOT checked: the cause (the test's C++ cut or its stdin hex handling, RecRing ringFill, the codec, or decode_all.read_mix_file); when it first broke (no bisect); whether the real /download path on a device is affected; whether other Linux-only tests in the area also fail (codec, lz, tick_before_t0_race_3359, duplicate_reply pass).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Root cause named with file:line; red on the old code, green on the fix
- [ ] #2 The test passes in WSL Ubuntu (g++) and the result is in the notes
- [ ] #3 Whether the device download path is affected is stated with evidence (host test or field read)
<!-- AC:END -->
