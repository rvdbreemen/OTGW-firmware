---
id: TASK-3986
title: >-
  GitHub #757 (dafik): external controller must periodically confirm SAT control
  (like PIC CS-expiry)
status: To Do
assignee: []
created_date: '2026-12-30 21:59'
labels:
  - sat
dependencies: []
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From GitHub issue #757 (dafik), via OMP-Coordinator 2026-12-30. Request: an external controller (e.g. Home Assistant) that drives SAT must confirm periodically that it is still in control, like the PIC CS-expiry. Timeout configurable, default off. If the confirmation stops, SAT gives control back to the thermostat and reports why; after that SAT needs an explicit re-enable. Only fresh confirmations count. Code references: SATcontrol.ino:769-790 and MQTT:9126-9159. No implementation now. SAT behaviour needs Sergeant D and a new ADR if Robert takes this up.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Not implemented: decision pending (needs-maintainer-ok); if taken up, Sergeant D decision + new ADR first.
<!-- AC:END -->
