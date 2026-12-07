---
id: TASK-3324
title: >-
  Remote telemetry: esp-tls session tickets in the shipped esp32-combo build
  (follow-up of TASK-2905 AC2)
status: In Progress
assignee:
  - '@otgw-poc-dev'
created_date: '2026-12-07T18:58:37Z'
updated_date: '2026-12-07T20:23:20Z'
labels:
  - remote-telemetry
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1255000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Follow-up of TASK-2905 AC2, which Robert dropped on 2026-12-07 (relayed by the coordinator 19:57). Read-only finding 2026-12-07: CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS is defined nowhere in the repo, and the ELFs of beta.574+46af8c8 and beta.577+ed0a2f4 have no esp_tls_get_client_session, so every telemetry upload is a full TLS handshake and the 'TLS resumed n' counter stays 0. Existing work: lane wt-poc-2905, commit 866e742e9 (env esp32-combo-tickets through custom_sdkconfig, unbuilt, unpushed, 72 commits behind origin/dev when last checked). The effect on the app partition (about 98 percent full) must be measured before this goes into esp32-combo. Also fix the stale comment 'PoC env only' at SATcontrol.ino:25 (remote telemetry is in the normal build, ADR-302); that is a comment-only change in a SAT file, coordinate with whoever is editing SATcontrol.ino.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 A build with CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS compiles and its ELF contains esp_tls_get_client_session; app partition size compared with the same tree without it, and the result stays within the 2.0.0 app-partition budget
- [ ] #2 On a PSRAM unit the upload line reads 'TLS resumed n full m' with n >= 1 after the second upload; a failed resumption falls back to a full handshake (host or bench evidence)
- [ ] #3 The stale comment 'PoC env only' at SATcontrol.ino:25 is corrected without any change in SAT behaviour
- [ ] #4 App headers and the rebuilt IDF library have the same esp_tls layout (evidence: a sizeof/offsetof check of struct esp_tls compiled against both, or an identical sdkconfig hash for the app and the library build)
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Research 2026-12-07 (otgw-poc-dev, host-side, no build, no src change). FACT, installed core (PLATFORMIO_CORE_DIR framework-arduinoespressif32-libs, esp32s3/qio_qspi/include/sdkconfig.h): CONFIG_MBEDTLS_CLIENT_SSL_SESSION_TICKETS=1 (line 1371) and CONFIG_MBEDTLS_SERVER_SSL_SESSION_TICKETS=1 (:1372) are ON, so mbedTLS can already do ticket resumption. CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS (the esp-tls layer our code in RemoteTelemetryDevice.h:121-182 waits for) is NOT in that sdkconfig.h.

FACT, the precompiled lib: esp32s3/lib/libesp-tls.a (278408 B) contains no esp_tls_get_client_session and no esp_tls_free_client_session (grep count 0 each). So a compile flag in our app cannot enable it. WORSE, ABI HAZARD: in esp32s3/include/esp-tls/esp_tls.h:228-230 the member client_session sits INSIDE struct esp_tls, before addr_family (:232). Defining CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS only in the app (for example -D in build_flags) would shift the layout of every member behind it compared with the precompiled library: undefined behaviour, not a resumed session. The macro must come from rebuilt IDF libraries (pioarduino hybrid compile with custom_sdkconfig, as env:esp32-combo-trim does, platformio.ini:323-336, long build, separate core dir) so header and library agree.

FACT, memory per saved session: mbedtls_ssl_session (mbedtls/ssl.h:1275 on) holds master[48], the ticket pointer and length, and the peer certificate chain, because CONFIG_MBEDTLS_SSL_KEEP_PEER_CERTIFICATE=1 (sdkconfig.h:1333). A saved session therefore carries a copy of the server certificate chain plus the ticket. Size NOT measured: it is the sum of the struct, the ticket (server dependent) and the parsed X.509 chain; needs one measurement (heap before and after esp_tls_get_client_session on a PSRAM unit). The copy is allocated through our mbedTLS allocator (RemoteTelemetryDevice.h:119, ADR-313 PSRAM first), and lives between uploads, so it is a new long-lived allocation: ADR-263/313 need a statement on it. Whether the server issues tickets: NOT checked (no request was made to the production host from this session); expectation from general TLS knowledge only, not evidence. Check with one openssl s_client -sess_out/-sess_in pair against the telemetry host, run by the coordinator or bench-tester, no payload.

Link to TASK-3325 (H list): tickets make one handshake cheaper (no key exchange and certificate verification; fewer bytes and CPU), they do NOT reduce the NUMBER of connects: every record still opens its own connection. The count is a separate question (bench run A/B, drain burst a' of the architect). Tickets and a burst are orthogonal; a burst of N records over one connection removes N-1 handshakes, tickets make the remaining ones cheaper. Proposed extra AC (not added, needs the coordinator): the esp_tls struct layout of the app headers equals the rebuilt library (build with the macro only through custom_sdkconfig, never a lone -D). Any firmware change from this needs an ADR (ADR-218/313 area) and a bench run.
<!-- SECTION:NOTES:END -->
