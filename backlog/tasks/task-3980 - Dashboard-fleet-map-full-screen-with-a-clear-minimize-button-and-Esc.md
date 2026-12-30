---
id: TASK-3980
title: 'Dashboard: fleet map full screen with a clear minimize button (and Esc)'
status: To Do
assignee: []
created_date: '2026-12-30 19:29'
updated_date: '2026-12-30T19:34:00Z'
labels:
  - dashboard
  - webui
  - ux
milestone: 2.1.0
dependencies: []
references:
  - TASK-3957
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Robert's request 2026-12-30 (screenshot fleet map): the map view in the dashboard must open full screen with a button (the small 'enlarge' arrow); in that full-screen view there must be a clear minimize/back-to-dashboard button (and Esc works). Keep zoom/centre/markers/legend and the existing back link; responsive desktop/mobile; no new external services; tests and before/after screenshots. Not in the 2.0.2 firmware release; handle after the 2.0.2 critical chain, at the dashboard release (Q11/Q15) or separately with Robert's yes. Owner Claude-dashboard-builder with Claude-ux-designer. Cross-ref TASK-3957.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The fleet map opens full screen from the small enlarge button and closes with a clear minimize/back-to-dashboard button and Esc.
- [ ] #2 Zoom, centre, markers, legend and the existing back link are kept; responsive desktop/mobile; no new external services.
- [ ] #3 Tests and before/after screenshots; same dashboard release as TASK-3957 if that is still open, else separate with Robert's yes.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-30 19:34 Q17 = A (Robert): TASK-3980 (map full screen + minimize/back button) goes into the planned dashboard release when it is green/tested/reviewed; same release as the counting line and TASK-3957; publication after green/review. Built and tested after the 2.0.2 firmware priority.

2026-12-30 19:34 (Robert, clarification): Q17/TASK-3980 is only for the DASHBOARD backend/frontend (OTGW-dashboard: map full screen + back button), NOT for the firmware and not for 2.0.2/2.0.3 firmware. Q17=A applies only to the dashboard release; no firmware change and no firmware release item. This firmware-backlog task is administration only.
<!-- SECTION:NOTES:END -->
