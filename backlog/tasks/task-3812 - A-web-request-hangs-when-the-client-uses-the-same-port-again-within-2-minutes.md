---
id: TASK-3812
title: A web request hangs when the client uses the same port again within 2 minutes
status: To Do
assignee:
  - '@otgw-dev-2'
created_date: '2026-12-24T08:18:38Z'
updated_date: '2026-12-24T08:21:24Z'
field_updated_at:
  content: '2026-12-24T08:21:24.065Z'
labels:
  - network
  - rest-api
  - bug
milestone: 2.0.0
dependencies: []
references:
  - OTGW-field-data/_comms/plan-reused-port_2026-12-24.md
  - OTGW-field-data/_comms/no-answer-12s_2026-12-24.md
  - ADR-394
priority: high
ordinal: 3768000
workflow_history:
  - at: '2026-12-24T08:18:39Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The gateway closes a web connection first, so its network stack (lwIP) remembers that pair of address and port for 2 x 60 s. When the client opens a new connection from the same port in that time, lwIP answers with a bare ACK and never makes the connection; the client waits until its own time limit. Every other connection in between pushes out the oldest remembered one (at most 16 connections are held), so it happens mostly on a quiet gateway.

Proven on a test OTGW32 without PSRAM on 2026-12-24 with a port chosen on purpose: the same port after 5, 30 and 90 s failed 4 of 4 each time, after 150 s 4 of 4 were good; with 4, 8 or 12 other connections in between 5 of 5 failed each time, with 15 or more 5 of 5 were good; 65 of 65 requests from new ports at the same moments were good. Also seen on beta.787 and beta.797, so it is not new.

Not explained yet: 0 of 3600 failures on the Classic S3 test unit where 3 to 4 were expected, and the 3 s cases on /health.

Way of the repair: ADR-394. A new connection request takes the place of the remembered connection when the conditions of that ADR hold. The first idea, forget the connection after a few seconds, is dropped. Limit: this repairs one proven cause, not every single request without an answer.

RC2 does not wait for this task.

Robert, interactive in the coordinator session, answer received about 09:04 on 2026-12-24: "Ja, in 2.0.0 (Recommended)". The question described the first idea; the method changed after it.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 port_memory_test.py is red on beta.823 and green on the repair
- [ ] #2 A request from a really new connection is answered
- [ ] #3 An old packet does not open a connection, shown by a test
<!-- AC:END -->
