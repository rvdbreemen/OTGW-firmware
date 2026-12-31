---
id: TASK-4006
title: >-
  Statistics 'Active gateway overrides' panel: refresh while the tab is open and
  keep rows on an error answer
status: In Progress
assignee:
  - '@claude-webui'
created_date: '2026-12-31T14:05:00Z'
updated_date: '2026-12-31T20:29:10Z'
field_updated_at:
  content: '2026-12-31T20:29:10.851Z'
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

2026-12-31 Claude-webui: built on top of TASK-3976, which already gave the list on Statistics the rows of Home. Every answer of the 15 s health poll now also draws the list on Statistics while that tab is open: no timer and no request of its own. An error answer (503, 500, 404, a broken connection) keeps the rows, on Home and in the panel too. Until the gateway has given a list the page says 'checking…' (an existing text, in all 21 packs), not 'No active gateway overrides'. The list of the PIC is no longer asked for before the board is known.

Evidence: statistics-overrides-rule-4006 (the functions of v2.js without a browser) 5 of 5 green; on the page of dev 393fdfa2b and on that of TASK-3976 and 3992 4 of 5 red, for the empty list, the error answer, the unknown start and the wrong board. Not run yet: the browser test statistics-overrides-4006, on the new and on the old page; so no acceptance criterion is ticked. Not verified: a build, a real unit.
<!-- SECTION:NOTES:END -->
