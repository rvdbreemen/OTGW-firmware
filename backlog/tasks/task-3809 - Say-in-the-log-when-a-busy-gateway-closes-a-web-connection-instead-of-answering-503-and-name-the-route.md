---
id: TASK-3809
title: >-
  Say in the log when a busy gateway closes a web connection instead of
  answering 503, and name the route
status: To Do
assignee: []
created_date: '2026-12-24T08:18:31Z'
labels:
  - rest-api
  - logging
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 3765000
workflow_history:
  - at: '2026-12-24T08:18:32Z'
    status: To Do
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
When the gateway is too busy for a web request it logs "REST BUSY: ... => 503" and counts a 503 (restAPI.ino, processAPI()). If the largest free memory block is below 4096 bytes at that moment, sendApiBusy() (restAPI.ino:288-292) closes the connection without an answer, on purpose, because building the answer could crash the gateway (TASK-2910). The log line then still says 503 and names no route. In the night of 2026-12-24 four closed connections in the bench runs (two on beta.787, one on beta.797, one on beta.805) looked like an unknown fault for that reason. The behaviour stays as it is; only the log line and the count become clear.

Evidence: OTGW-field-data/_comms/no-answer-12s_2026-12-24.md (last part), bench-76/797/heavy, bench-unit2/805/heavy.

Robert, interactive in the coordinator session, answer received about 08:57 on 2026-12-24: "Logregel weinig geheugen, Bouwlogboek controleert, Eén regel voor getallen" (all three small tasks chosen).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The log line names the route and says whether the gateway answered 503 or closed the connection.
- [ ] #2 A closed connection can be told apart from an answered 503 in the counters, without more static RAM than the limit allows.
- [ ] #3 A host test shows both cases: a largest block above and below 4096 bytes; it is red on the old code.
- [ ] #4 The behaviour towards the client does not change.
<!-- AC:END -->
