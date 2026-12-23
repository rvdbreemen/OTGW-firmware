---
id: TASK-3616
title: >-
  test_remote_telemetry_local_file fails on Linux: read_mix_file gets the
  OTGWMIX1 header but 0 ring entries
status: To Do
assignee:
  - '@claude'
created_date: '2026-12-20T16:00:15Z'
updated_date: '2026-12-23T23:39:21Z'
field_updated_at:
  content: '2026-12-23T23:39:21.450Z'
labels:
  - bug
milestone: 2.1.0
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
- [x] #1 Root cause named with file:line; red on the old code, green on the fix
- [x] #2 The test passes in WSL Ubuntu (g++) and the result is in the notes
- [ ] #3 Whether the device download path is affected is stated with evidence (host test or field read)
<!-- AC:END -->

## Implementation Plan

<!-- SECTION:PLAN:BEGIN -->
Fix plan (otgw-dev-2 2026-12-21, from reading the code; no run yet). Likely cause: TASK-3217 (780793433, ADR-315) made rtel::ringFill return 0 when no local recording window is set: 'if (!r.winSet) return 0;' at src/OTGW-firmware/RecRing.h:236; the window is set only by RecRing::localStart (RecRing.h:177). The harness in tests/test_remote_telemetry_local_file.py (SRC, after ring.init) never calls localStart, so the download loop gets 0 bytes after the header: exactly '0 != 68'. The device path calls remoteTelemetryRing.localStart(from) when a local recording starts (RemoteTelemetryDevice.h:1593) before ringFill (:1686), so the device download is by this reading not affected: the download serves the recording window only (decision 6 in that comment). Steps: (1) red: the current file in WSL fails '0 != N' (already shown 2026-12-20); (2) test-only fix: call ring.localStart(1000) (the first seq the harness writes) right after ring.init, and keep the window open; (3) green in WSL, one single-file run, count in the notes; (4) mutant: remove the localStart line again and show red; (5) check the two other tests that set the window (test_remote_telemetry_seq_fail_closed.py, test_rtel_two_mb_upload_and_local.py) still pass; (6) the device-download claim stays a code reading unless a host test of the /download handler exists; say so. No src change, no bump.
<!-- SECTION:PLAN:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Run 2026-12-21 (otgw-dev-2, WSL Ubuntu g++ 13.3, python3 tests/test_remote_telemetry_local_file.py, one file each): RED before (2026-12-20 on c9ad2000d 'AssertionError: 0 != 68'; on a clean archive of 398107493 '0 != 69'); GREEN with ring.localStart(1000) after ring.init: 'Ran 1 test ... OK' (05:56:51-05:57:07); MUTANT with that line removed again: 'AssertionError: 0 != 68', FAILED; fix restored. The two other window tests on this host: python -m pytest -q tests/test_remote_telemetry_seq_fail_closed.py tests/test_rtel_two_mb_upload_and_local.py: 18 passed. Root cause confirmed by the red/green/mutant: the harness never opened the local window that ringFill requires since TASK-3217 (RecRing.h:236). Test-only change, no src, no bump. NOT verified: the device /download path (code reading only: RemoteTelemetryDevice.h:1593 calls localStart before ringFill at :1686; no host test of the handler).

Gates for e5265d27b (pushed 2026-12-21 in 0b4a9eb8d..974c49a67): no build (test-only, no src). python evaluate.py --quick was SKIPPED by the coordinator's decision (2026-12-21 06:00: 'evaluate --quick is skipped by my decision because the change is one test line proven red/green/mutant in WSL'). Push-gate: '[push-gate] ok: 4 commits checked, 0 findings'. AC3 (device download path) stays open: code reading only.

AC3 (device download path) after the field reads of 2026-12-21 (otgw-dev-2): remote telemetry cannot show the local /download path, so the two tier A field rows in TASK-3615 do not bear on it. AC3 stays open; the ways to close it: a host test of the /download handler (RemoteTelemetryDevice.h:1686 with localStart at :1593), or a bench run that downloads a local recording and decodes it with tools/remote-telemetry/decode_all.py.

Milestone 2.0.0 to 2.1.0. Robert, interactive, read back 00:08 on 2026-12-24 by the coordinator: "Ja, alle negen (Recommended)", for TASK-3126, 3142 and 3385 to 2.0.1 and TASK-3448, 3462, 3500, 3616, 3645 and 3646 to 2.1.0. Status and criteria unchanged.
<!-- SECTION:NOTES:END -->
