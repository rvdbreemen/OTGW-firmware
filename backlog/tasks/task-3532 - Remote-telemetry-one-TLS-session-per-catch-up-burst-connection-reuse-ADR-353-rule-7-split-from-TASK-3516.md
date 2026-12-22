---
id: TASK-3532
title: >-
  Remote telemetry: one TLS session per catch-up burst (connection reuse,
  ADR-353 rule 7), split from TASK-3516
status: To Do
assignee: []
created_date: '2026-12-18T00:30:42Z'
updated_date: '2026-12-22T01:34:42Z'
labels:
  - remote-telemetry
milestone: 2.1.0
dependencies: []
priority: low
ordinal: 1445000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Split from TASK-3516 (coordinator decision 2026-12-18: not in 2.0.0). remoteTelemetryUpload() opens one RemoteTelemetryTls per send and stops it; ADR-353 rule 7 wants the burst of up to 5 records on one reused TLS connection. Needs its own review and bench: socket ownership across sends, and the TLS heap budget (TASK-3001 gate). The accepted drain time of ADR-353 already assumes a resumed session per send, so this is an optimisation, not a requirement.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 One TLS session carries the whole burst (up to 5 sends), closed at the end of the burst or at the first failure
- [ ] #2 Heap and largest-block watermark during a burst on the PSRAM unit, before and after, numbers kept with run count and spread
- [ ] #3 Drain time of a backlog on the PSRAM bench unit before and after, with the limiter named
- [ ] #4 Host test goes red on the one-session-per-send code and green after
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-22: this task file existed only in a local lane and is brought to dev unchanged by the agentic setup review (TASK-3684), so that it cannot get lost and its number stays taken. The code and evidence are still on the local branch lane/task-3516; the status above is the one of that lane and was not checked against dev.
<!-- SECTION:NOTES:END -->
