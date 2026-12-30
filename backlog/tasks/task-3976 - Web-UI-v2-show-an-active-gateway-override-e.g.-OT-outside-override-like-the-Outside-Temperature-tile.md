---
id: TASK-3976
title: >-
  Web UI v2: show an active gateway override (e.g. OT outside override) like the
  Outside Temperature tile
status: To Do
assignee: []
created_date: '2026-12-30 18:06'
updated_date: '2026-12-30T18:06:00Z'
labels:
  - webui
  - ux
milestone: 2.1.0
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's request in #nederlandse-ondersteuning (messages 1587893944539152426 and 1587894178245906566, reply to 1587893607497597211): make an active gateway override visible in the v2 web page in the same way as the Outside Temperature tile, or with a clear override marking/explanation. Use existing sources: /api/v2/otgw/overrides, Active gateway overrides in Statistics, HA Toutside_override; no new firmware API if the data is available. v2 only (1.x is maintenance; later separate). Clear difference between measured Outside Temperature and the override value; no false value when no override is active. Test locally and describe what was not tested. Owner Claude-webui, design with Claude-ux-designer.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 When an override is active (e.g. OT outside override), the v2 page shows it like the Outside Temperature tile or with a clear override marking/explanation, using the existing /api/v2/otgw/overrides data.
- [ ] #2 The measured outside temperature and the override value are clearly distinguished; with no active override no value is shown.
- [ ] #3 Tested locally; what was not tested is written down; v2 only, no new firmware API.
<!-- AC:END -->
