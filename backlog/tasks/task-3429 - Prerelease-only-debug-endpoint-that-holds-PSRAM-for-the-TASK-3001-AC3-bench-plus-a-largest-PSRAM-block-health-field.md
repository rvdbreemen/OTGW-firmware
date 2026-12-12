---
id: TASK-3429
title: >-
  Prerelease-only debug endpoint that holds PSRAM for the TASK-3001 AC3 bench,
  plus a largest-PSRAM-block health field
status: To Do
assignee: []
created_date: '2026-12-12T01:31:14Z'
updated_date: '2026-12-12T01:32:13Z'
labels:
  - remote-telemetry
  - bench
milestone: 2.0.0
dependencies: []
references:
  - OTGW-architect-evidence/2026-12-12/benchplan-313-answers.md
  - src/OTGW-firmware/restAPI.ino
  - src/OTGW-firmware/RemoteTelemetryDevice.h
priority: medium
ordinal: 1362000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
WHY. TASK-3001 AC3 (bench on .63: with PSRAM forced short the upload fails and retries, WiFi stays connected, internal min_free stays above 3072) has no mechanism today. The recorder send queue always leaves REMOTE_TELEMETRY_PSRAM_SPARE = 160 KB of PSRAM free (RemoteTelemetryDevice.h:272-279, :1302-1308), and the only debug probe, POST /api/v2/debug/cbufprobe (restAPI.ino:2352-2382, prerelease-only under the TASK-3104 guard at :2457-2461), frees its 8 KB at once. ADR-313 (Proposed) moves every mbedTLS user to PSRAM first, so a full or fragmented PSRAM is the case where the TASK-3001 floor (RemoteTelemetryPolicy.h:85-89) is the last guard of internal RAM; bench f1f9bf5 (2026-11-21) saw internal min free fall to 772 B before that floor existed. ADR-313:145 also names the largest PSRAM block for its Verification item 4, and /api/v2/health does not report it (printed only in the init warning, RemoteTelemetryDevice.h:1322-1325). WHAT. (1) POST /api/v2/debug/psramhold?leave=N next to cbufprobe, under the same #if defined(_VERSION_PRERELEASE) guard and admin-protected like the other debug routes: it allocates PSRAM blocks and holds them until free PSRAM is below N bytes, and answers with free PSRAM and the largest PSRAM block before and after; POST /api/v2/debug/psramhold?release=1 frees every held block; a reboot frees them too. (2) One health field with the largest free PSRAM block (heap_caps_get_largest_free_block(MALLOC_CAP_SPIRAM)). NOT IN SCOPE: any change of the TLS allocator, the floor or the recorder. SOURCE: coordinator approval 2026-12-12 of option A of the architect's G5 answer (OTGW-architect-evidence/2026-12-12/benchplan-313-answers.md); the health field is the coordinator's call (c) in the same approval. Built by otgw-dev after TASK-3341 slice A or by otgw-poc-dev after TASK-3423, whoever is free first; the coordinator assigns. If it is not built by the bench day, TASK-3001 AC3 becomes a waiver question for Robert.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A host test compiles the real psramhold handler (or its hold and release core cut from restAPI.ino) against stubbed heap_caps functions and shows: with leave=N the stubbed free PSRAM ends below N, the answer reports free PSRAM and the largest block before and after, and release=1 frees every held block (stub free count equals alloc count). Red on the code before (no handler), green on the fix
- [ ] #2 A stable build has no psramhold code: the route sits inside the existing #if defined(_VERSION_PRERELEASE) region of handleDebugDump (restAPI.ino:2457-2461), and the token scan of tests/test_rest_gate_diag.py (:297) is extended with psramhold so it fails when a psramhold line lies outside that region. Shown red on a mutant that moves the route out of the guard, green on the fix
- [ ] #3 The health endpoint (GET /api/v2/health) reports the largest free PSRAM block in one new field (0 on a board without PSRAM), and docs/api/openapi.yaml describes it. A host test or the existing health test pins the field name and its source (heap_caps_get_largest_free_block with MALLOC_CAP_SPIRAM)
- [ ] #4 python evaluate.py --quick shows no new FAIL. The commit carries its own prerelease bump (bin/bump-prerelease.sh). An esp32-combo build through build.bat succeeds (log checked, not only the exit code)
- [ ] #5 otgw-bench-tester, on .63 arm A of the ADR-313 session: psramhold with leave of about 8 KB, then 2 upload cycles: remote_telemetry.tls_refused rises, connect_fails rises and the upload retries, WiFi stays connected, hd_min_free_heap stays above 3072, and the new health field shows the largest PSRAM block drop; then release=1 and the next upload succeeds and the field recovers. One line in the build ledger; the bench-tester ticks this AC itself, and with it TASK-3001 AC3
<!-- AC:END -->
