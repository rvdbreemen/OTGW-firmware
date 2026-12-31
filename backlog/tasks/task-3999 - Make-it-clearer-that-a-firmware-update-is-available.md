---
id: TASK-3999
title: Make it clearer that a firmware update is available
status: Done
assignee:
  - '@claude-webui'
created_date: '2026-12-31T08:40:00Z'
updated_date: '2026-12-31T16:41:00Z'
labels:
  - ux
milestone: m-5
dependencies: []
priority: high
field_updated_at:
  status: '2026-12-31T10:43:20.293Z'
  content: '2026-12-31T10:43:20.293Z'
workflow_history:
  - at: '2026-12-31T10:43:20Z'
    from: To Do
    status: In Progress
    checked: {ac: [1, 2]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Request of Robert (DM 1588111755660501083, 2026-12-31): 'can you make it more obvious that there is an update available?'. Scope: web UI/status/notification (make the existing update notice clearer without a new protocol; no auto-update). Assess after 2.0.3 (2.0.4/2.1.x; Claude-webui candidate; light). Milestone 2.1.0.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The update-available notice in the web UI is clearly visible (where the current notice is) without a new protocol.
- [x] #2 No auto-update; unit and browser test or screenshot.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 08:40 candidate owner: Claude-webui (light); assess after 2.0.3.

2026-12-31 09:10 Robert 10:05 (DM 1588117521888845865): in 2.0.3 today; keep it small; use existing texts, no new i18n strings; targeted browser test; code+review+test deadline ~11:45.

2026-12-31 09:54 UX agreed on the design. Claude-webui still has to re-run/complete the missing result of diyless-power-cut-3709 (exit 143, last tests from line 293) before landing, and put TASK-3999 on the new tip of lane/task-3981-tests (data/ only). Follow-up ideas for later (not 2.0.3): layout shift because the update bar appears ~30 s after load; first-time users who did not answer 'Check for new versions?' see only the old small chip and never the bar.

2026-12-31 Claude-webui, lane/claude-3999. OMP-Coordinator passed on Robert's wish to have this in 2.0.3 (DM 1588117521888845865). The notice was a small grey chip of 11.5 px between the other chips. It is now a bar over the full width of the header: 16 px text, contrast 7.9, Install as a button of 44 px, the cross 44 px in the corner. No new texts, no change to the check itself (ADR-262), no auto-update; hiding until a newer version works as before.

Evidence (OTGW-field-data/_evidence/task-3999): update-notice-clear-3999 3 of 3 red on the page of cec93e36c and 3 of 3 green on the new page (1280 light, 375 dark, 320 light, also with long German texts); update-check-github 20 of 20; update-chip-install-phone 2 of 2; evaluate.py --quick 0 failed. Pictures in voor/ and na/. Not verified: a build, a real unit, right-hand side of the bar in all 21 languages.

Full run of diyless-power-cut-3709 on the new page: 22 passed, 0 failed. The first run was cut off by a time limit of 240 s of my own. Design review by Claude-ux-designer: agreed for 2.0.3. For later: the bar comes about 30 s after loading and moves the page down; who has not answered the question 'Check for new versions?' only sees the small chip.

2026-12-31 16:39 shipped in v2.0.3 (76fbdcc19); 3/3 browser cases green on 23119548f.
<!-- SECTION:NOTES:END -->
