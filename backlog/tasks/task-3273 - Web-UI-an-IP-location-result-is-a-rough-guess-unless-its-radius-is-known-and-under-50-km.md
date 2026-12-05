---
id: TASK-3273
title: >-
  Web UI: an IP location result is a rough guess unless its radius is known and
  under 50 km
status: Done
assignee:
  - '@claude'
created_date: '2026-12-04 23:14'
updated_date: '2026-12-05 01:34'
labels:
  - 2.x
milestone: 2.0.0
dependencies: []
priority: medium
ordinal: 1254000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
The IP-result card of the location dialog warns only when g.km > LOC_ROUGH_KM (v2.js), so a GeoJS radius of exactly 50 km and an unknown radius get no rough-guess warning while the real risk is a wrong city. Fix inside ADR-318 (no new host): rough = km === null || km >= 50. Source: coordinator 2026-12-05 00:24, review docs/reviews/2026-12-05_geolocation-helper-page/review.md.
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Host test: GeoJS accuracy 50 and no accuracy both show the rough-guess warning with Change first, red on origin/dev, green on the fix; accuracy 20 and 49 keep Use first without warning
- [x] #2 i18n-lang, i18n-no-hardcoded and evaluate.py --quick show no new failure
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
2026-12-05 00:2x: fix v2.js (rough = km === null || km >= LOC_ROUGH_KM, one line). Tests tests/webui/location-dialog-3227.test.mjs: 4 new cases (radius 50, none, 20, 49). RED on origin/dev 940e33ec0: 20 tests, 18 pass, 2 fail (radius 50 and no radius: no warning, Use first). GREEN on the fix: 20/20. i18n-lang 6/6, i18n-no-hardcoded 3/3, evaluate.py --quick 0 failed. Optional town-search start tab NOT done (not asked as a must; the existing Change button reaches it in one click). No new text, no new key, no new host. Commit c5a545bf6 on lane/ba-georough, banner beta.550 (claimed by other lanes too; whoever pushes first keeps it). Not verified: real GeoJS answer, any build or hardware.

2026-12-05 02:50 LANDED on origin/dev as 8bf475844 (banner beta.551). Bench PASS on .63 (ledger line 2026-12-05 02:26 bench-tester (c)): GeoJS radius 50 and no radius show the rough-guess warning with Change before Use; radius 20 shows none; location 0,0 restored. Host test location-dialog-3227 20/20 on the rebased commit, evaluate.py --quick 104 passed 0 failed.
<!-- SECTION:NOTES:END -->
