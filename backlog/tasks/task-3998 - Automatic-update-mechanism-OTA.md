---
id: TASK-3998
title: Automatic update mechanism (OTA)
status: To Do
assignee: []
created_date: '2026-12-31 08:38'
updated_date: '2026-12-31T09:04:00Z'
labels:
  - needs-maintainer-ok
milestone: '2.2'
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Idea of Robert (DM 1588111555369767059, 2026-12-31 09:37 local: 'Idea: can we do an automatic update mechanism?'). No instruction; assess after 2.0.3. Scope to assess: opt-in default off; release channel/version check; integrity/signing; no inbound HTTPS/WSS; outbound TLS only on PSRAM (ADR-218); security/rollback; testability. Needs an ADR (architecture/security/new mechanism). Milestone 2.2. Do not build now.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 Assessment (architect) after 2.0.3 recorded in this task.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 09:04 Robert (via OMP-Coordinator): first a plan + analysis + research into existing OTA/auto-update mechanisms for comparable ESP32 firmware. Scope is research/plan, no build. Deliverables: plan, analysis, research. Milestone 2.2 / needs-maintainer-ok stays. Claude-architect delivers OTGW-field-data/_comms/auto-update-assessment-20261231.md.
<!-- SECTION:NOTES:END -->
