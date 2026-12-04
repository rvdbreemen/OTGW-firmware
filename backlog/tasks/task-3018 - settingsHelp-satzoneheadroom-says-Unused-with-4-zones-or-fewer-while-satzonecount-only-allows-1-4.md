---
id: TASK-3018
title: >-
  settingsHelp: satzoneheadroom says 'Unused with 4 zones or fewer' while
  satzonecount only allows 1-4
status: Done
assignee:
  - '@claude'
created_date: '2026-11-21T17:04:00Z'
updated_date: '2026-12-04 14:04'
labels:
  - sat
  - docs
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1134000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by otgw-webui while drafting TASK-3014 (2026-11-21). settingsHelp.h describes satzoneheadroom as unused with 4 zones or fewer, but satzonecount is limited to 1..4, so as written the headroom never applies. Either the help text is wrong (check where iZoneHeadroom is used in SATcontrol.ino) or the range is. Fix the text or the range, regenerate settingsHelpGz.h.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [ ] #1 The code path that reads the zone headroom is cited (file:line) and the help text states when it applies
- [ ] #2 settingsHelpGz.h regenerated, test_progmem_assets_deflated green
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-04 15:0x: the setting no longer exists. TASK-3089 (commit fdef714e1, 2026-11-25) removed satzoneheadroom end to end: git grep 'satzoneheadroom' on origin/dev 34482bdf3 finds it only in releases, CHANGELOG, a design mockup and the removal test; settingsHelp.h, restAPI.ino, v2 settings JSON golden and i18n packs have no entry.

Evidence: python -m pytest tests/test_sat_zone_headroom_removed.py gives 8 passed (asserts the key is gone from settingsHelp, restAPI, settingStuff, the golden and nl/de/el). An older local commit 9abc7876b (reword of the help text, 1019 commits behind, never pushed) is superseded by the removal and was dropped with its branch.

AC1 and AC2 as written no longer apply (no help text, no setting to cite). Proposal: close as Done, obsolete by TASK-3089, with the coordinator's OK quoted in the final summary.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Obsolete, closed on the coordinator's word: 'Coordinator 2026-12-04 15:28: obsolete, TASK-3089 removed the setting; Done as obsolete.' ACs 1 and 2 are waived as moot (no setting, no help text, nothing to regenerate); risk that stays: none; follow-up: none. Evidence: git grep on origin/dev 34482bdf3 finds satzoneheadroom only in releases, CHANGELOG, a mockup and tests/test_sat_zone_headroom_removed.py, which passes 8/8 here.
<!-- SECTION:FINAL_SUMMARY:END -->
