---
id: TASK-3999
title: Make it clearer that a firmware update is available
status: To Do
assignee:
  - '@claude-webui'
created_date: '2026-12-31 08:40'
updated_date: '2026-12-31T09:54:00Z'
labels:
  - ux
milestone: m-5
dependencies: []
priority: high
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Request of Robert (DM 1588111755660501083, 2026-12-31): 'can you make it more obvious that there is an update available?'. Scope: web UI/status/notification (make the existing update notice clearer without a new protocol; no auto-update). Assess after 2.0.3 (2.0.4/2.1.x; Claude-webui candidate; light). Milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The update-available notice in the web UI is clearly visible (where the current notice is) without a new protocol.
- [ ] #2 No auto-update; unit and browser test or screenshot.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 08:40 candidate owner: Claude-webui (light); assess after 2.0.3.

2026-12-31 09:10 Robert 10:05 (DM 1588117521888845865): in 2.0.3 today; keep it small; use existing texts, no new i18n strings; targeted browser test; code+review+test deadline ~11:45.

2026-12-31 09:54 UX agreed on the design. Claude-webui still has to re-run/complete the missing result of diyless-power-cut-3709 (exit 143, last tests from line 293) before landing, and put TASK-3999 on the new tip of lane/task-3981-tests (data/ only). Follow-up ideas for later (not 2.0.3): layout shift because the update bar appears ~30 s after load; first-time users who did not answer 'Check for new versions?' see only the old small chip and never the bar.
<!-- SECTION:NOTES:END -->
