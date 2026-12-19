---
id: TASK-3584
title: >-
  feat-2.0.0: port TASK-3444 (1.x, GH #715 A) — no own PR= polling while a
  port-25238 client holds the PIC
status: In Progress
assignee:
  - '@claude'
created_date: '2026-12-19T09:17:16Z'
updated_date: '2026-12-19T09:18:14Z'
labels:
  - github
  - port-1x
milestone: 2.0.0
dependencies: []
priority: high
ordinal: 1477000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
GH #715 A applies to dev on PIC boards: queryOTGWgatewaymode(), queryNextPICsetting() and pollPicTempSensor() send PR= commands whose answers are echoed to port 25238 and confuse pyotgw/HA. Port the guard on OTGWstream.connectedCount() > 0 (SimpleTelnetCore has connectedCount()). Robert, interactive 09:16 UTC 2026-12-19: "5. A" (port every applicable 1.x fix to 2.x except #715 C, which gets a separate task with the ADR-177 trade-off).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 While a port-25238 client is connected, the firmware sends no periodic PR= of its own (the first gateway-mode query still runs when unknown).
- [ ] #2 Host test: fails on origin/dev, passes on the fix.
- [ ] #3 Bench: verified on a 2.x unit by the bench-tester (build ledger line).
<!-- AC:END -->
