---
id: TASK-2905
title: >-
  Remote telemetry: SATTICK always recorded, TLS session resumption, second send
  slot on PSRAM boards, bench job
status: In Review
assignee:
  - '@claude'
created_date: '2026-11-15T14:48:00Z'
updated_date: '2026-12-23T23:39:32Z'
field_updated_at:
  content: '2026-12-23T23:39:32.012Z'
labels:
  - cloud-recording
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1007000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert 2026-11-15 answers: 1 A (SATTICK always to the recorder while it records, not to telnet; SAT behaviour unchanged), 2 C (accept that the Cloudflare edge can read the payload; no device-side encryption), 3 A (TLS session resumption), 4 A (a second send slot on PSRAM boards only; without PSRAM the loss stays reported in SEC_LOST), 5 B (rate limit per IP stays), 6 yes (write the bench job), 7 no (PocketBase not on the Synology yet: the migration may stay edited in place). Research branch only.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 SATTICK reaches the recorder with SAT debug off, and goes to telnet only with SAT debug on (no double record); build compiles
- [ ] #2 Uploads use esp-tls with client session tickets; a failed resumption falls back to a full handshake; build compiles
- [x] #3 PSRAM boards queue two records; boards without PSRAM keep one slot; host-testable part tested
- [x] #4 Bench job written for the bench-tester with every on-device check of TASK-2901, 1971, 1972 and this task
- [x] #5 Decision 2 C recorded in the docs
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-11-15 evidence. (1) SATTICK: SATTickTf in SATcontrol.ino (both SATTICK sites): SAT debug on -> DebugTf as before (recorded from telnet once), off -> cloudRecSatTickf() (recorder only, same vsnprintf text, format matched against crec::SAT_FORMATS); normal builds get a no-op stub, single macro definition (the Arduino prototype pass reads both #if branches and warned on a two-branch define). (2) TLS resumption: CloudRecTls (Stream over esp-tls, cfg.client_session, ticket kept after any HTTP answer, a failed resumed connect retried once in full; counters 'TLS resumed n full m' in the upload line); CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS=y in the env. Found on the way: the pioarduino hybrid compile never copied mbedTLS's nested archives, so poc.1-poc.4 linked the prebuilt Arduino mbedTLS (no dynamic buffers, no tickets) and esp-tls with tickets failed to link (esp_mbedtls_dynamic_set_rx_buf_static). scripts/tlsdyn_mbedtls_libs.py (pre: extra script, checkprogsize post action before pioarduino's copy) copies them; the poc.5 ELF now has esp_mbedtls_free_buf, esp_mbedtls_reset_free_rx_buffer, esp_mbedtls_dynamic_set_rx_buf_static, esp_tls_get_client_session, mbedtls_ssl_get_session. A new custom_sdkconfig line needed sdkconfig.esp32-combo-tlsdyn deleted first. (3) Send queue: crec::Slot/slotFree/slotOldest in CloudRecPolicy.h, slot 1 from platformPsramAllocOnce; tests/test_cloudrec_policy.py queue test (1 slot: 4 lost, oldest 13; 2 slots: 3 lost, oldest 11) passes, a mutant that sends the newest first fails. (4) Bench job: docs/diagnostics/cloudrec-bench-job.md (13 checks, quick tunnel for a Cloudflare certificate). (5) Decision 2 C in cloud-telemetry-completeness.md and the PocketBase README. Build esp32-combo-tlsdyn 2.0.0-poc.5 exit 0: RAM 155,820 B, app 2,250,611 B (98.1 %, 42 KB left: the rebuilt mbedTLS is 21 KB smaller). evaluate --quick 0 FAIL 0 WARN; codec, policy, lz tests OK. AC 1 and 2 need the bench (checks 6, 8, 9).

2026-12-05 08:5x otgw-docs: milestone set to 2.0.0 (was none or 2.1.0). Reason: Robert decided today (interactive, relayed by the coordinator 08:50) that remote telemetry is IN 2.0.0.

2026-12-07 21:0x otgw-docs, name map (verified at origin/dev b627262d0, code and rename commit read; the dated evidence above keeps the names it was written with and is not edited). Rename commit 76747d8d8 (TASK-2901, 'rename CloudRec to RemoteTelemetry, no cloud in the code'). cloudRecSatTickf is remoteTelemetrySatTickf (RemoteTelemetry.h:25; used by SATTickTf at SATcontrol.ino:28 and the two SATTICK sites :8547 and :9007). CloudRecTls is RemoteTelemetryTls (RemoteTelemetryDevice.h:133). The namespace crec is rtel: crec::SAT_FORMATS is rtel::SAT_FORMATS (RemoteTelemetryCodec.h:189); crec::Slot, slotFree and slotOldest are rtel::Slot, rtel::slotFree and rtel::slotOldest (RemoteTelemetryPolicy.h:93, :102, :107). CloudRecPolicy.h is RemoteTelemetryPolicy.h. tests/test_cloudrec_policy.py is tests/test_remote_telemetry_policy.py. Label 'cloud-recording' and the title word 'Cloud recorder' are the old wording; not changed here, the coordinator decides on a rename.

Status of the ACs on 2026-12-07, by otgw-docs from the files, no new measurement: #3, #4 and #5 are ticked and keep their wording. #1 (SATTICK reaches the recorder with SAT debug off, telnet only with SAT debug on) stays a telnet measurement through a bench run by the bench-tester; code side read: SATTickTf sends to DebugTf with state.debug.bSAT on and to remoteTelemetrySatTickf otherwise (SATcontrol.ino:28). #2 (esp-tls session tickets) is left as written, as ordered by the coordinator (20:59): its follow-up is TASK-3324, which was not yet on origin/dev when this note was written; the shipped esp32-combo build has no ticket path (CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS is guarded by #ifdef in RemoteTelemetryDevice.h:125-174, and the 2026-12-07 field capture shows 'resumed 0 full 1618'). The description line 'Research branch only' is superseded: remote telemetry ships in the normal build (ADR-302).

2026-12-09 (otgw-docs, origin/dev a773b2629): title renamed 'Cloud recorder' to 'Remote telemetry' (same ID). Nothing new to close: AC1 (SATTICK with SAT debug off, no double record) is read in code but not run on a device, so it needs the bench-tester; AC2 (esp-tls session tickets) is not in the shipped esp32-combo build and is carried by TASK-3324 (In Progress, 0/4); the field capture of 2026-12-07 shows 'resumed 0 full 1618'. AC3-5 are ticked. The task stays In Progress until AC1 has a bench ledger line and AC2 is either met through TASK-3324 or reworded or waived with Robert's words.

2026-12-10 backlog audit (otgw-docs, read-only checks at origin/dev 8c44a9278, no new measurement): moved to In Review by the maintainer rule (Robert, interactive 20:13: "Audit all backlog "in progress" tasks, and check them off one by one. Force them to done if needed, you have my permission to evaluate the options, the optimal is that they move to done when the code has landed in dev branch and is in a build. If the AC require field testing then you are allowed to move them to in review. If they are on a remote or other branch move them there to the done if you can. If they are waiting for a local test, move tasks to review if they are more than 7 days old and waiting for something that we cannot control, or move them to done when the AC is not expected to be forfilled soon."). SATTICK and the second send slot are on dev since beta.522 (AC3-AC5 ticked). Open AC1 (SATTICK with SAT debug off, telnet only with SAT debug on) is read in code but needs a bench-tester telnet measurement. Open AC2 (esp-tls session tickets) is not in the shipped esp32-combo build and is carried by TASK-3324.

Host-test close-out 2026-12-20 (otgw-dev), AC1 (not ticked, see end). New tests/test_sat_tick_recorder_route_2905.py, Ran 5 OK native MSVC and WSL g++. Part A compiles the REAL SATTickTf macro line cut from SATcontrol.ino with counters for DebugTf (telnet) and remoteTelemetrySatTickf (recorder): SAT debug on = 1 telnet, 0 recorder; SAT debug off = 0 telnet, 1 recorder; each argument evaluated exactly once (2 evals for 2 args) on both paths. Part B: every SATTickTf call site literal in SATcontrol.ino equals one of the two rtel::SAT_FORMATS (RemoteTelemetryCodec.h) and both formats have a producer; the recorder function drops unknown formats silently (RemoteTelemetryDevice.h remoteTelemetrySatTickf: 'if (fi < 0) return;'), so a drifted literal would never reach it. RED on mutants of the real source, each restored (git status clean for src): SATcontrol.ino branches swapped FAILED (failures=2), both sinks FAILED (failures=2), dhw format drifted FAILED (failures=2); unmutated OK. Honest limits: no old code to run red against (SATTickTf is the feature itself); the real remoteTelemetrySatTickf and its ring are not compiled here, so this does not show a unit recording a tick. Build: SATTickTf and TASK-2905 are in v2.0.0-beta.522 and beta.642 (git grep). AC1 stays unticked: 'build compiles' is not evidence from this session, and the on-device telnet check is a bench row; under Robert's rule of 2026-12-17 (landed + published beta, bench = host) it can close, coordinator decides. AC2 (esp-tls session tickets): no host test possible: the shipped build has no ticket path (CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS guarded by #ifdef in RemoteTelemetryDevice.h:122-143, field capture of 2026-12-07 shows resumed 0 full 1618); carried by TASK-3324. Nothing written for AC2.

AC1 ticked 2026-12-20 on the coordinator's YES (checked git grep SATTickTf v2.0.0-beta.642 -- SATcontrol.ino: 3 hits; beta.642 is a published GitHub prerelease of 2026-12-17). Robert's hard rule, verbatim (interactive 2026-12-17 09:37): 'Dan bewijst de code in het veld het. Dan kan de taak afgesloten worden. Dit is een harde regel. Bench test = Host test.' Evidence: tests/test_sat_tick_recorder_route_2905.py Ran 5 OK (push 10f942b02), red on 3 mutants of the real SATcontrol.ino. Honest limits: no old code to run red against (the macro is the feature); the real recorder function and its ring are not compiled on the host.

AC2 stays open: not self-verifiable here (the shipped build has no ticket path), carried by TASK-3324; the task stays open until 3324 decides. Correction of my earlier note: the phrase 'twice-free' was changed to 'exactly once' by a direct file edit, which breaks the CLI-only rule; this note records that, no further edit.

Milestone 2.0.0 to 2.1.0. Robert, interactive, read back 00:10 on 2026-12-24 by the coordinator: "Ja, naar 2.1.0 (Recommended)", for TASK-3324 and TASK-2905. This replaces for these two tasks his earlier words "Alles in 2.0.0 opnemen. Niet uitstellen tot 2.1.0". Status and criteria unchanged.
<!-- SECTION:NOTES:END -->
