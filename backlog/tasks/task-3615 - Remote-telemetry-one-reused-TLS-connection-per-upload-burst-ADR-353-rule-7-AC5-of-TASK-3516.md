---
id: TASK-3615
title: >-
  Remote telemetry: one reused TLS connection per upload burst (ADR-353 rule 7,
  AC5 of TASK-3516)
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-20T13:24:25Z'
updated_date: '2026-12-20T14:05:01Z'
labels:
  - telemetry
  - firmware
  - enhancement
milestone: 2.0.0
dependencies:
  - TASK-3516
priority: medium
ordinal: 3608000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
TASK-3516 landed the scheduled catch-up tokens (burst B = 5 records at least 300 ms apart, then a fixed 2.5 s gap, R = 24 a minute; 7d2e72964 and 410e57596, beta.682/683), but every record still opens its own esp-tls connection. ADR-353 rule 7 and AC5 of TASK-3516 ask for the burst on ONE reused connection, so a catch-up of 5 records costs one TLS handshake and not five. This task moves AC5 out of TASK-3516. Scope: RemoteTelemetryDevice.h upload path (the esp-tls connection of TASK-2905, the token code remoteTelemetryMayUpload/tokenSpend, the heap gate of TASK-2901 and the internal RAM floor of TASK-3001). Part of the ADR-353 scope, no new maintainer decision needed. Refs: TASK-3516, docs/adr/ADR-353-*.md, tools/remote-telemetry.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 host test: a burst of up to 5 records uses one connection (one connect and one TLS handshake counted by a connection model), red on the current code (5 connects), green on the change
- [ ] #2 the connection is closed after the burst, at the first failure (the burst ends and returns to the backoff ladder), when the heap gate refuses, or when restInFlightNow() reports a waiting REST request; host test for each end
- [ ] #3 the scheduled token rules of TASK-3516 stay green unchanged (tests/test_remote_telemetry_tokens.py: 24.00 a minute, burst at most 5, at most 28 per 60 s), and the internal RAM floor of TASK-3001 holds while the connection is kept open between records of a burst
- [ ] #4 logins per burst counted: zero extra logins while the token is valid; the refusal, cursor and duplicate rules (TASK-3363) unchanged, existing remote telemetry tests green
- [ ] #5 bench through the coordinator: the bench-tester forces an outage on a PSRAM unit and records connects per burst and the drain rate after recovery (telnet seq/HTTP lines); when the bench cannot run it, a remote telemetry field row after the beta per the 2026-12-16 rule
<!-- AC:END -->
