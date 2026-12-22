---
id: TASK-3468
title: >-
  Remote telemetry upload: log which phase stalled and the mbedTLS error when a
  send ends with HTTP 0; count lost-reply duplicates separately from failures
status: To Do
assignee: []
created_date: '2026-12-16T14:04:01Z'
updated_date: '2026-12-22T12:04:24Z'
labels:
  - firmware
  - remote-telemetry
milestone: 2.1.0
dependencies: []
priority: medium
ordinal: 1378000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
A remote telemetry send that ends with HTTP 0 cannot be diagnosed from the log: it does not say which phase stalled (connect, TLS handshake, write, first byte) or give the mbedTLS error, and a resend that the server answers with a duplicate (HTTP 400, OUT_DUPLICATE) is not counted at all, so 'failed' hides lost replies. Facts below are from the coordinator, verified 2026-12-16, not re-verified by the architect.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The log line of every non-200 upload carries phase timings (connect, handshake, write, first byte) in ms
- [ ] #2 A send that ends with status 0 logs the mbedTLS error code
- [ ] #3 A distinct counter for delivered after a lost reply (DUPLICATE answer on the resend of a seq whose earlier attempt failed), separate from failed; the device info and the telnet line show it
- [ ] #4 Robert decides what failed means (one question with consequences, put to him by the coordinator); his words quoted in the task notes
- [ ] #5 Host test red on the old classify code then green on the real classify code (RemoteTelemetryPolicy.h), not a re-implementation
- [ ] #6 A bench capture shows the new fields on a real non-200
- [ ] #7 The log label '(N B sent)' is corrected: it is the compressed record size, not the bytes sent
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Facts (coordinator, verified 2026-12-16): bench unit .63 on build 635+39dd86b showed failed 0 to 5 in about 75 min. Telnet lines: 'remoteTeleme(1298): telemetry: seq ...607 2097 B (786 B sent) HTTP 0 in 19375 ms; TLS resumed 0 full 573' and a second HTTP 0 in 22236 ms; one HTTP 400 on the retry.

Classification (coordinator, verified 2026-12-16): the HTTP 400 on the retry is OUT_DUPLICATE per RemoteTelemetryPolicy.h l.56-62 and is not counted in failed. Code: RemoteTelemetryDevice.h l.1294-1295 (counting), status read l.961-966, stream timeout 10000 ms l.1176, write stall l.197.

PocketBase read (coordinator, verified 2026-12-16): seq ...607 stored at 14:39:22.9 local, inside the first attempt (the reply was lost); seq ...610 stored at 14:41:42.3 after the first attempt ended (request not stored, the retry stored). Same pattern in beta.628 (2026-12-12 soak: seq ...608 HTTP 0 in 15666 ms, then HTTP 400); rate about 1 in 100 sends; none in beta.630.

Context (coordinator, verified 2026-12-16): TLS session tickets are compiled out (CONFIG_ESP_TLS_CLIENT_SESSION_TICKETS not set), so every upload is a full handshake (573 per boot). The '(786 B sent)' in the log is the compressed record size, not bytes sent: the label is misleading.

Not in scope (coordinator): TLS session tickets (library rule), shorter timeouts (would turn 7 s successes into retries), keep-alive. Created by the architect on the coordinator's order, plan only, no code. Agent: Claude (otgw-architect), 2026-12-16.

Milestone moved from 2.0.0 to 2.1.0 on the answer of Robert van den Breemen to the 2.0.0 scope question: "A. 66 plus die vier (Recommended)" (interactive, 12:40, 2026-12-22, relayed by the coordinator).
<!-- SECTION:NOTES:END -->
