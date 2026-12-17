---
id: TASK-3001
title: >-
  Remote telemetry TLS allocator: refuse a large internal-RAM fallback below a
  floor instead of spilling
status: Done
assignee:
  - '@claude'
created_date: '2026-11-21T12:27:00Z'
updated_date: '2026-12-17T09:43:27Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1125000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-2937 (bench f1f9bf5, 2026-11-21): remoteTelemetryTlsCalloc (RemoteTelemetryDevice.h) tries PSRAM and then falls back to internal RAM for every block. With PSRAM full, TLS buffers spilled into internal RAM and the internal minimum free fell to 2664 B (below ADR-030 CRITICAL 3072). The allocator also serves the WiFi supplicant's crypto, so a refusal must be limited (e.g. blocks >= 4 KB, internal free after the allocation below 8192 B) so WPA keeps working; the upload then fails and retries later.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 A block of 4 KB or more is refused when the internal free heap after it would drop below the floor; smaller blocks keep the fallback
- [x] #2 A host test drives the real allocator with PSRAM exhausted and shows the refusal, red on the code before
- [ ] #3 Bench on .63: with PSRAM forced short the upload fails and retries, WiFi stays connected, internal min_free stays above 3072
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-21 coordinator: precondition for remote telemetry (TASK-2937) in any PUBLIC beta.

2026-11-21 implemented on lane-5e-trim: rtel::tlsInternalOk(want, internalFree) in RemoteTelemetryPolicy.h (blocks < 4096 B always allowed, larger ones only while internal RAM keeps >= 8192 B free after them); remoteTelemetryTlsCalloc() asks it before the internal fallback, counts refusals (health tls_refused). Evidence: tests/test_remote_telemetry_tls_floor.py compiles the REAL allocator + policy against stubs (PSRAM exhausted, internal free chosen): a small 512 B block at 6000 B free allowed, 16 KB at 20000 B free refused + counted, 16 KB at 40000 B allowed, PSRAM path unchanged; on the old code it fails (no rtel::tlsInternalOk). Single files no_addresses, queue, queue_evict, roots_der OK. AC #3 (bench with PSRAM forced short: upload fails and retries, WiFi stays up, internal min_free > 3072) still open; needs a build + 09.

2026-11-21: deferred to 2026-11-25 (token budget, Robert via coordinator). Commits stay as they are, no builds, no new work until then. The .63 25 h soak of 464a188 runs unattended; 09 reads only the end result.

2026-12-05 08:5x otgw-docs: milestone set to 2.0.0 (was none or 2.1.0). Reason: Robert decided today (interactive, relayed by the coordinator 08:50) that remote telemetry is IN 2.0.0.

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). Code on dev (bf04037e1), first in beta.522; AC1, AC2 ticked (host test red before). Open AC3 (bench on .63 with PSRAM forced short: upload fails and retries, WiFi stays up, internal min_free above 3072) needs a fault-injection bench run by the bench-tester.

Waiver AC3 (Robert, interactive 09:37): "Reden is, als de code geland is, en de bench resultaten uitblijven, maar de betas wel gepubliceerd. Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Analyseer elke openstaande taak via deze regel, en zorg dat taken in progress en review hier mee afgestreept worden als dat nodig is. Verder Rond je taken af. Bench test = Host test." for "Bench on .63: with PSRAM forced short the upload fails and retries, WiFi stays connected, internal min_free stays above 3072"

2026-12-17 (otgw-architect): closed under Rule of Robert 2026-12-17 09:37 (relayed by the coordinator): Real allocator and policy compiled on the host, green 4/4, red before the change by construction, in beta.522.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Closed 2026-12-17 under Robert's rule of 09:37 (landed code, published beta, bench test = host test). Code bf04037e1, first published beta v2.0.0-beta.522. Host tests run this session by the otgw-architect analysis: tests/test_remote_telemetry_tls_floor.py: Ran 4 tests in 17.923s / OK (red on old: recorded: docstring and notes 'fails on the code before (no rtel::tlsInternalOk, compile error = red)'). Open ACs: AC3 waived (bench/field/build/decision AC, host test is the substitute). NOT shown: Red is a compile error on the old code (symbol missing), recorded, not re-run by me. Follow-up: none. Analysis table: OTGW-field-data/_comms/rule_field_proves_code_2026-12-17.md.
<!-- SECTION:FINAL_SUMMARY:END -->
