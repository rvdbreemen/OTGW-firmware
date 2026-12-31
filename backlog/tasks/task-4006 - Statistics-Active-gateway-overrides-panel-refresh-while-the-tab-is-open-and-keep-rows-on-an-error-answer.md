---
id: TASK-4006
title: >-
  Statistics 'Active gateway overrides' panel: refresh while the tab is open and
  keep rows on an error answer
status: Done
assignee:
  - '@claude-webui'
created_date: '2026-12-31T14:05:00Z'
updated_date: '2026-12-31T20:39:00Z'
labels:
  - bug
milestone: 2.0.4
dependencies: []
priority: medium
field_updated_at:
  content: '2026-12-31T20:29:35.889Z'
workflow_history:
  - at: '2026-12-31T20:29:35Z'
    checked: {ac: [1, 2, 3]}
---
## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
From Claude-webui 2026-12-31 (explanation of the empty panel in the 2.0.3 bench). Existing page bug, not firmware, not new in 2.0.3: the panel fetches its list once when Monitor > Statistics opens (v2.js:2686, fetchStatsPanels 7834) and never refreshes; an error (503) shows 'No active gateway overrides'. No effect on control; firmware list correct. Owner candidate Claude-webui; 2.0.4. Evidence: OTGW-field-data/bench-203-prod-76fbdcc and bench-smoke-203b3.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 The panel refreshes while the tab is open.
- [x] #2 An error answer keeps the rows (no 'No active gateway overrides').
- [x] #3 Page test red before and green after.
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-31 14:04 explanation (Claude-webui): the panel fetches its list once when the tab opens (v2.js:2686, fetchStatsPanels 7834); in the 2.0.3 bench it opened before the replay started on a just-restarted unit; bad gateway.3 was also 21-31 s old. Also an error answer (503) shows 'No active gateway overrides'. No effect on control; not new in 2.0.3; badge on Home and Connection use fetchOverrides and keep rows.

2026-12-31 19:20 landing notes: commit 6a531d989 (beta.4); AC3 red on old = line 2, green on new = line 1 of lijst-204.txt; ACs still open on dev until block 1 green.

2026-12-31 Claude-webui: built on top of TASK-3976, which already gave the list on Statistics the rows of Home. Every answer of the 15 s health poll now also draws the list on Statistics while that tab is open: no timer and no request of its own. An error answer (503, 500, 404, a broken connection) keeps the rows, on Home and in the panel too. Until the gateway has given a list the page says 'checking…' (an existing text, in all 21 packs), not 'No active gateway overrides'. The list of the PIC is no longer asked for before the board is known.

Evidence: statistics-overrides-rule-4006 (the functions of v2.js without a browser) 5 of 5 green; on the page of dev 393fdfa2b and on that of TASK-3976 and 3992 4 of 5 red, for the empty list, the error answer, the unknown start and the wrong board. Not run yet: the browser test statistics-overrides-4006, on the new and on the old page; so no acceptance criterion is ticked. Not verified: a build, a real unit.

2026-12-31 21:25 Claude-webui: browser round on 6a531d989. statistics-overrides-4006 green in Chrome: an override that starts while the tab is open appears without a click, stays on a 503 and a 500, and goes when it ended. The same test on the old page is red with 'No active gateway overrides'. statistics-overrides-rule-4006 5 of 5 green, 4 of 5 red on dev 393fdfa2b. Output: OTGW-field-data/_evidence/task-3992/statistics-overrides-4006.tap and oud-statistics-overrides-4006.tap. Not tested: a real gateway.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Implemented in lane/claude-204 442602d12, landed on dev 40e15aef2 (2.0.4-beta.4). While Statistics is open the existing 15 s check redraws the override list without extra requests; an error answer keeps the rows; 'checking...' before the first list. Evidence: page test statistics-overrides-rule-4006 5/5 green, 4/5 red on dev and on 3976+3992; browser 1/1 + 5/5. Not verified: build, real device, native speakers. Same bug in 'Boiler unsupported messages': TASK-4008.
<!-- SECTION:FINAL_SUMMARY:END -->
