---
id: TASK-3324
title: >-
  Remote telemetry: esp-tls session tickets in the shipped esp32-combo build
  (follow-up of TASK-2905 AC2)
status: To Do
assignee: []
created_date: '2026-12-07T18:58:37Z'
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
<!-- AC:END -->
