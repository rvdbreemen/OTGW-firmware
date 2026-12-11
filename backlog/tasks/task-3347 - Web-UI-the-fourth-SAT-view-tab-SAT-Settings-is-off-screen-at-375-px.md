---
id: TASK-3347
title: 'Web UI: the fourth SAT view tab ''SAT Settings'' is off screen at 375 px'
status: Done
assignee:
  - '@claude'
created_date: '2026-12-09T23:31:12Z'
updated_date: '2026-12-11T14:46:39Z'
labels:
  - webui
milestone: 2.0.0
dependencies: []
priority: low
ordinal: 1300000
---

## Description

<!-- SECTION:DESCRIPTION:BEGIN -->
Found by the ux-designer (PROPOSAL.md section 11 B, compare-phone-375.png): at 375 px the .sat-views strip (v2.css, overflow-x:auto) shows Thermostat, Control and half of Technical; the fourth tab 'SAT Settings' is outside the visible strip and nothing but the edge fade tells a phone user it exists. Observation only, not measured on a real phone. Candidate fixes: shorter sub-labels, or the same wrap treatment as the SAT rail (step 1 of the rail task).
<!-- SECTION:DESCRIPTION:END -->

## Acceptance Criteria
<!-- AC:BEGIN -->
- [x] #1 Red first: on origin/dev at 320, 375 and 390 px the SAT Settings tab lies outside the visible strip (getBoundingClientRect against the strip), with screenshots
- [x] #2 All four SAT view tabs are visible and tappable at 320, 375 and 390 px without sideways scrolling (wrap or shorter labels: the choice and the screenshots in the notes), nothing overflows between 899 and 1280 px, in en, nl, de and el
- [x] #3 The neighbour webui tests that read .sat-views or the view buttons stay green and python evaluate.py --quick shows no new FAIL
<!-- AC:END -->

## Implementation Notes

<!-- SECTION:NOTES:BEGIN -->
Lane wt-ux-3347 from origin/dev bd9e2f5d9. Fix is v2.css only, one block under @media(max-width:719px): .sat-views flex-wrap, .satview-btn flex 1 1 calc(50% - 1px), min-width 0, padding 8px sideways, white-space normal, text-align center, a hairline under the inactive tabs. The overflow properties of .sat-views are left as they were on purpose (TASK-1350 guard tests/webui/tab-strip-no-vscroll.test.mjs).

Choice: wrap, not shorter labels. The four tab labels alone are about 350 px against 343 px visible at 375 px (reviewer arithmetic, SAT-RAIL-SECOND-READ D4-1), and nl and el are longer. Breakpoint 719 px is the existing phone breakpoint (v2.css min-height 44 rule). Measured: from 720 px all four tabs fit one row in en, nl, de and el; en and de also fit at 599 px, nl and el do not (3 of 4), so the wrap has to start above 599 px.

AC1 red first: new test tests/webui/sat-views-wrap-3347.test.mjs (en, nl, de, el; widths 320, 375, 390, 599, 719, 720, 899, 900, 1280; getBoundingClientRect of each tab against the strip) on the unchanged CSS, 4 of 4 tests fail. Tabs inside the strip at 320 / 375 / 390 px: en 2/4 2/4 2/4, nl 1/4 2/4 2/4 (3/4 at 599), de 2/4 2/4 2/4, el 1/4 2/4 2/4 (3/4 at 599); the strip scrolls and the edge fade is on. Headless Chrome with a classic scrollbar (clientWidth 305 at 320). Screenshots before-en-320/375/390.png in OTGW-field-data/ux-satnav-2026-12-09/3347/. Log: the red run lists every failing width.

AC2 green: the same test on the final bytes, 4 of 4 pass, 9 widths x 4 languages: all four tabs inside the strip, no sideways scroll, no edge fade, no page overflow; under 720 px at most two rows and every tab at least 44 by 44 px; from 720 px one row. Screenshots after-en-320/375/390.png, after-el-320.png, after-nl-375.png, after-en-375-dark.png (synthetic data) in the same folder.

AC3 stays open. evaluate.py --quick on the final bytes: 111 checks, 0 FAIL. Neighbour tests, one file per call: green (earlier CSS, before overflow:visible was dropped): a11y-structure 12/12, contrast-tokens 5/5, credit-hit-area-3249 25/25, credit-hit-area-3295 10/10, help-popover-real-page-3058 6/6, sat-beta-notice 1/1, sat-page-order 1/1; tab-strip-no-vscroll 1/1 (7 checks) green on the final bytes. NOT run: the low-memory reaper stopped the loop; 9 files remain: sat-settings-locked-when-off, sat-settings-tab-3284, sat-sun-source-hint, sat-zones-status-3019, settings-fetch-retry, v2-settings-sat-followups, sat-rail-layout-3345, sat-rail-structure-3345, sat-rail-behaviour-3345. Not restarted on my own.

Not measured: a real phone (headless Chrome, synthetic data only), a native reader of the nl, de and el layout (no new strings). Observation, unchanged by this task: the page tab strip (Home, SAT, Monitor, Settings, Advanced) also scrolls sideways at 320 to 390 px with its edge fade. Chrome profile dirs otgw-cdp-* went from 45 to 145 during this work while other sessions also ran Chrome; the leak is TASK-3348 and cannot be attributed per run.

AC3 evidence, lane rebased onto origin/dev 99a2c1614 (commit 3985dd399, patch-id equal to the pre-rebase commit; no re-bump needed, origin/dev is still beta.593 and the lane is beta.594). python evaluate.py --quick on the rebased tree: 111 checks, 0 FAIL. Neighbour tests, one file per call, under the shared chrome-run.lock, every file exit 0. On the rebased bytes: sat-views-wrap-3347 4/4, tab-strip-no-vscroll 1/1, a11y-structure 12/12, contrast-tokens 5/5, credit-hit-area-3249 25/25, credit-hit-area-3295 10/10, help-popover-real-page-3058 6/6, sat-beta-notice 1/1, sat-page-order 1/1. On the pre-rebase bytes (bd9e2f5d9 plus this change; origin/dev changed no data/ file in between, only tests/webui/lib/page-harness.mjs and the update-github tests): sat-settings-locked-when-off 6/6, sat-settings-tab-3284 10/10, sat-sun-source-hint 4/4, sat-zones-status-3019 4/4, settings-fetch-retry 2/2, v2-settings-sat-followups 1/1, sat-rail-layout-3345 2/2, sat-rail-structure-3345 5/5, sat-rail-behaviour-3345 7/7.

Process: the low-memory reaper stopped my first neighbour loop at 85 percent commit charge after 7 files; the rest ran after the coordinator's go, one file per call, charge 70 to 77 percent at each start, no build lock. My otgw-cdp profile dirs were removed after each file by a script that removes new dirs no process references; one run removed more dirs than one file creates, so it may have taken a leaked dir of another session. Status stays In Progress: push needs the coordinator's slot, then the web UI bundle build and bench via the coordinator.

Restack 2026-12-11: beta.594 landed on origin/dev through TASK-3336 (b2e3ab6dd). The lane was recreated on b2e3ab6dd: the three real files are byte-identical to the earlier commit (patch-id of v2.css plus the test equal before and after), the bump was redone with bin/bump-prerelease.sh to beta.595 (59 files staged; build-stamp churn in version.h and version.hash restored by hand only where it was not the bump). The wrap test was repeated once on the restacked bytes under chrome-run.lock, commit charge 78.2 percent at the start: sat-views-wrap-3347 4 of 4 green. The other 17 neighbour files ran on the previous bytes (parent 99a2c1614, beta.594); only the bump banners and version.h differ between the two trees, no data/ file other than FSexplorer.html and version.hash changed upstream, so they were not repeated. Earlier notes that name beta.594 and commit 3985dd399 or dad6428b9 refer to the pre-restack commits.
<!-- SECTION:NOTES:END -->

## Final Summary

<!-- SECTION:FINAL_SUMMARY:BEGIN -->
Shipped on origin/dev as f46668f4f (stack 178e48ea2, beta.599 to 603), benched as part of build 2.0.0-beta.602+1a955d8 on unit .76 (ledger OTGW-field-data/_builds/2.0.0-beta.602+1a955d8.md, bench-tester lines of 2026-12-11).
The fix is one block in v2.css under @media(max-width:719px): the four SAT view tabs wrap to two rows of two instead of scrolling sideways. Wrap was chosen over shorter labels because the four labels alone are about 350 px against 343 px visible at 375 px, and nl and el are longer.
AC1 (red first): tests/webui/sat-views-wrap-3347.test.mjs on the unchanged CSS fails 4 of 4 (en, nl, de, el; widths 320, 375, 390, 599, 719, 720, 899, 900, 1280; getBoundingClientRect of each tab against the strip). Tabs inside the strip at 320/375/390 px before: en 2 of 4, nl 1/2/2 of 4, de 2 of 4, el 1/2/2 of 4, the strip scrolls and the edge fade is on. Screenshots before-en-320, before-en-375, before-en-390 in OTGW-field-data/ux-satnav-2026-12-09/3347/.
AC2: the same test on the final bytes passes 4 of 4: all four tabs inside the strip, no sideways scroll, no edge fade, no page overflow, at most two rows and every tab at least 44 by 44 px under 720 px, one row from 720 px, in en, nl, de and el. Screenshots after-en-320, -375, -390, after-el-320, after-nl-375, after-en-375-dark in the same folder. On hardware (bench-tester ledger line, .76 real page, headless Chrome): 4 of 4 tabs inside the strip at 320, 375, 390, 599 and 719 px, 2 rows, no sideways scroll, edge fade absent, smallest tab 136 x 52 px at 320 px, one row at 720 and 1280 px, 0 exceptions.
AC3: tab-strip-no-vscroll (TASK-1350 guard), a11y-structure 12/12, contrast-tokens 5/5, credit-hit-area-3249 25/25, credit-hit-area-3295 10/10, help-popover-real-page-3058 6/6, sat-beta-notice, sat-page-order, sat-settings-locked-when-off 6/6, sat-settings-tab-3284 10/10, sat-rail-layout/structure/behaviour-3345 green, one file per call. After the restack and again on the pushed stack: 32 page files, 0 fail, 0 skipped, python evaluate.py --quick 105 passed, 0 failed.
NOT verified: a real phone (headless Chrome with synthetic data only, also on the bench); a native reader of the nl, de and el layout (no new strings). The page tab strip (Home, SAT, Monitor, Settings, Advanced) still scrolls sideways at 320 to 390 px with its edge fade: unchanged by this task.
<!-- SECTION:FINAL_SUMMARY:END -->
