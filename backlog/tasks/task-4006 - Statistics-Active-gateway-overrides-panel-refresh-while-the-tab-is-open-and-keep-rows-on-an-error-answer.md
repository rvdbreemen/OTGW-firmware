---
id: TASK-4006
title: >-
  Statistics 'Active gateway overrides' panel: refresh while the tab is open and
  keep rows on an error answer
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2026-12-31 14:05'
updated_date: '2026-12-31T19:22:00Z'
labels:
  - bug
milestone: 2.0.4
dependencies: []
priority: medium
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-webui 2026-12-31 (explanation of the empty panel in the 2.0.3 bench). Existing page bug, not firmware, not new in 2.0.3: the panel fetches its list once when Monitor > Statistics opens (v2.js:2686, fetchStatsPanels 7834) and never refreshes; an error (503) shows 'No active gateway overrides'. No effect on control; firmware list correct. Owner candidate Claude-webui; 2.0.4. Evidence: OTGW-field-data/bench-203-prod-76fbdcc and bench-smoke-203b3.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The panel refreshes while the tab is open.
- [ ] #2 An error answer keeps the rows (no 'No active gateway overrides').
- [ ] #3 Page test red before and green after.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 14:04 explanation (Claude-webui): the panel fetches its list once when the tab opens (v2.js:2686, fetchStatsPanels 7834); in the 2.0.3 bench it opened before the replay started on a just-restarted unit; bad gateway.3 was also 21-31 s old. Also an error answer (503) shows 'No active gateway overrides'. No effect on control; not new in 2.0.3; badge on Home and Connection use fetchOverrides and keep rows.

2026-12-31 19:20 landing notes: commit 6a531d989 (beta.4); AC3 red on old = line 2, green on new = line 1 of lijst-204.txt; ACs still open on dev until block 1 green.
<!-- SECTION:NOTES:END -->
